"""Closed events (Gamma) -> one row per market: area, type, fee rate, dates, the resolved payout, token ids.

    python -m experiments.fade_vs_ride.build_meta --events gamma_events_closed.jsonl.gz --out markets_meta.parquet
"""
from __future__ import annotations

import argparse
import gzip
import json
from datetime import datetime

import pandas as pd

from .categorize import area, fee_rate, market_type


def _list(v) -> list:
    if isinstance(v, list):
        return v
    if isinstance(v, str) and v.strip().startswith("["):
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            return []
    return []


def _ts(v):
    if not v:
        return pd.NaT
    s = str(v).strip().replace(" ", "T", 1)
    if s.endswith("+00"):
        s += ":00"
    try:
        return pd.Timestamp(datetime.fromisoformat(s.replace("Z", "+00:00"))).tz_convert("UTC")
    except ValueError:
        try:
            return pd.Timestamp(v, tz="UTC")
        except Exception:
            return pd.NaT


def payout_yes(m: dict) -> float | None:
    """The first outcome's payout once resolved: 1, 0, or 0.5 for a voided market. Markets from the AMM era (late
    2022) report the final pool price instead of the payout (Argentina's World Cup market: 0.9993), so a closed
    market within a cent of 0 or 1 is read as resolved there. Anything else is left unresolved and dropped."""
    prices = []
    for p in _list(m.get("outcomePrices")):
        try:
            prices.append(float(p))
        except (TypeError, ValueError):
            prices.append(None)
    if len(prices) != 2 or prices[0] is None or prices[1] is None:
        return None
    p0 = prices[0]
    if abs(p0 - 0.5) < 1e-9:
        return 0.5
    if p0 >= 0.99:
        return 1.0
    if p0 <= 0.01:
        return 0.0
    return None


def rows(path: str):
    for e in read_events(path):
        tag_text = " ".join(t.get("slug") or "" for t in e.get("tags") or [])
        series = " ".join(s.get("slug") or "" for s in e.get("series") or [])
        if e.get("seriesSlug"):
            series = (series + " " + e["seriesSlug"]).strip()
        ms = e.get("markets") or []
        neg = bool(e.get("enableNegRisk") or e.get("negRisk"))
        for m in ms:
            q = m.get("question") or ""
            a = area(f"{tag_text} {series}", q)
            outs = _list(m.get("outcomes"))
            toks = _list(m.get("clobTokenIds"))
            yield {
                "market_id": str(m.get("id")),
                "condition_id": m.get("conditionId"),
                "question": q,
                "group_item": m.get("groupItemTitle"),
                "event_id": str(e.get("id")),
                "event_slug": e.get("slug"),
                "event_title": e.get("title"),
                "tags": tag_text,
                "series": series,
                "area": a,
                "mtype": market_type(q, len(ms), neg or bool(m.get("negRisk")), m.get("sportsMarketType"), outs),
                "neg_risk": neg or bool(m.get("negRisk")),
                "neg_risk_other": bool(m.get("negRiskOther")),
                "n_event_markets": len(ms),
                "sports_type": m.get("sportsMarketType"),
                "fee_type": m.get("feeType"),
                "fee_rate": fee_rate(m.get("feeType"), a, q),
                "created_at": _ts(m.get("createdAt")),
                "start_date": _ts(m.get("startDate")),
                "end_date": _ts(m.get("endDate")),
                "closed_time": _ts(m.get("closedTime")),
                "outcomes": json.dumps(outs),
                "payout_yes": payout_yes(m),
                "uma_status": m.get("umaResolutionStatus"),
                "archived": bool(m.get("archived")),
                "volume": float(m.get("volumeNum") or 0.0),
                "token_yes": str(toks[0]) if len(toks) > 0 else None,
                "token_no": str(toks[1]) if len(toks) > 1 else None,
            }


def read_events(path: str):
    """The events dump, tolerant of a file still being written (stops at the last whole line)."""
    import zlib
    with open(path, "rb") as f:
        d, buf = zlib.decompressobj(16 + zlib.MAX_WBITS), b""
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            buf += d.decompress(chunk)
            i = buf.rfind(b"\n")
            if i >= 0:
                for line in buf[:i].split(b"\n"):
                    if line:
                        yield json.loads(line)
                buf = buf[i + 1:]


def from_shared(shared: str, events: str | None, universe_ids: list | None = None) -> pd.DataFrame:
    """Labels for every market that was ever liquid, from the shared gamma pull (markets.parquet: market tags, dates,
    outcomes; event_markets.parquet: every outcome of the multi-outcome events), with the event tags from our own
    events pull where we have them. Markets that only appear in our events pull (intraday ones, mostly) are added with
    their close time, so the universe can tell they were shut by the end of the day."""
    m = pd.read_parquet(f"{shared}/markets.parquet")
    em = pd.read_parquet(f"{shared}/event_markets.parquet", columns=["event_id", "market_id"])
    n_ev = em.groupby("event_id")["market_id"].nunique()
    n_ev = n_ev.combine(m.groupby("event_id")["market_id"].nunique(), max, fill_value=0)
    ev_tags, extra = {}, []
    if events:
        for e in read_events(events):
            ev_tags[str(e.get("id"))] = " ".join(t.get("slug") or "" for t in e.get("tags") or [])
            for mk in e.get("markets") or []:
                extra.append((str(mk.get("id")), _ts(mk.get("closedTime")), str(e.get("id"))))
    recs = []
    for r in m.itertuples(index=False):
        mtags = " ".join(_list(r.tag_slugs)) if isinstance(r.tag_slugs, str) else ""
        series = r.series_slug if isinstance(r.series_slug, str) else ""
        tag_text = f"{ev_tags.get(str(r.event_id), '')} {mtags} {series}".strip()
        outs = _list(r.outcomes)
        toks = _list(r.clob_token_ids)
        a = area(tag_text, r.question, r.category)
        n = int(n_ev.get(r.event_id, 1))
        recs.append({
            "market_id": str(r.market_id), "condition_id": r.condition_id, "question": r.question,
            "group_item": r.group_item_title, "event_id": str(r.event_id), "event_slug": r.event_slug,
            "event_title": r.event_title, "tags": tag_text, "series": series, "area": a,
            "mtype": market_type(r.question, n, bool(r.neg_risk), r.sports_market_type, outs),
            "neg_risk": bool(r.neg_risk), "n_event_markets": n, "sports_type": r.sports_market_type,
            "fee_type": r.fee_type, "fee_rate": fee_rate(r.fee_type, a, r.question),
            "created_at": _ts(r.created_at), "start_date": _ts(r.start_date), "end_date": _ts(r.end_date),
            "closed_time": _ts(r.closed_time) if r.closed else pd.NaT, "outcomes": json.dumps(outs),
            "payout_yes": payout_yes({"outcomePrices": r.outcome_prices}) if r.closed else None,
            "uma_status": r.uma_resolution_status, "archived": bool(r.archived), "volume": float(r.volume or 0.0),
            "token_yes": str(toks[0]) if toks else None, "token_no": str(toks[1]) if len(toks) > 1 else None,
            "labelled": True})
    df = pd.DataFrame(recs)
    have = set(df["market_id"])
    ex = pd.DataFrame([x for x in extra if x[0] not in have], columns=["market_id", "closed_time", "event_id"])
    ex = ex.drop_duplicates("market_id").assign(labelled=False)
    if universe_ids is not None:
        # markets our universe reaches that the shared pull never saw: label them from our own events pull
        want = set(map(str, universe_ids)) - have
        full = pd.DataFrame([r for r in rows(events) if r["market_id"] in want]) if events and want else pd.DataFrame()
        if len(full):
            full = full.drop_duplicates("market_id")
            full["labelled"] = True
            ex = ex[~ex["market_id"].isin(set(full["market_id"]))]
            df = pd.concat([df, full], ignore_index=True)
    df = pd.concat([df, ex], ignore_index=True)
    for c in ("created_at", "start_date", "end_date", "closed_time"):
        df[c] = pd.to_datetime(df[c], utc=True)
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", help="our closed-events pull (gzip jsonl); may be partial")
    ap.add_argument("--shared", help="the shared poly-history folder (markets.parquet, event_markets.parquet)")
    ap.add_argument("--universe", help="csv with the market_id of every market the universe reaches (label them all)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.shared:
        ids = pd.read_csv(a.universe, dtype=str)["market_id"].tolist() if a.universe else None
        df = from_shared(a.shared, a.events, ids)
    else:
        df = pd.DataFrame(rows(a.events)).drop_duplicates("market_id", keep="first")
        df["labelled"] = True
    df.to_parquet(a.out, index=False)
    lab = df[df["labelled"]]
    print(f"{len(df)} markets ({len(lab)} labelled) -> {a.out}")
    print(lab["area"].value_counts().to_string())
    print(lab["mtype"].value_counts().to_string())
    print("resolved:", lab["payout_yes"].notna().sum(), " voided:", (lab["payout_yes"] == 0.5).sum())


if __name__ == "__main__":
    main()
