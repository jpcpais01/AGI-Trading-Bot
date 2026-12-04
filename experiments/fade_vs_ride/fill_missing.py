"""Universe markets that neither the shared table nor our closed-events pull labels (mostly one market of an event
that is still open, like one date of a multi-date question): look each one up on Gamma's /markets by id, with its
tags, and label it the same way. Rewrites the labels file in place.

    python -m experiments.fade_vs_ride.fill_missing --meta markets_meta.parquet --universe universe_tokens.csv
"""
from __future__ import annotations

import argparse
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

from .build_meta import _list, _ts, payout_yes
from .categorize import area, fee_rate, market_type

GAMMA = "https://gamma-api.polymarket.com"
HEAD = {"User-Agent": "research-backtest/0.1", "Accept-Encoding": "gzip"}


def get(params: list[tuple[str, str]], tries: int = 8) -> list:
    url = f"{GAMMA}/markets?{urllib.parse.urlencode(params)}"
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=60) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < tries - 1:
                time.sleep(min(60, 2 ** i))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if i < tries - 1:
                time.sleep(min(60, 2 ** i))
                continue
            raise
    return []


def lookup(ids: list[str], batch: int = 40) -> list[dict]:
    out = []
    for k in range(0, len(ids), batch):
        chunk = ids[k:k + batch]
        for closed in ("true", "false"):
            out += get([("closed", closed), ("include_tag", "true"), ("limit", str(batch))] + [("id", i) for i in chunk])
        if (k // batch) % 25 == 0:
            print(f"  {k + len(chunk)}/{len(ids)} looked up, {len(out)} found", flush=True)
    return out


def label(ms: list[dict], meta: pd.DataFrame) -> pd.DataFrame:
    ev_of = {str(m.get("id")): str((m.get("events") or [{}])[0].get("id")) for m in ms}
    n_known = meta[meta["labelled"]].groupby("event_id")["market_id"].nunique()
    n_new = pd.Series(list(ev_of.values())).value_counts()
    rows = []
    for m in ms:
        e = (m.get("events") or [{}])[0]
        eid = str(e.get("id"))
        tag_text = " ".join(t.get("slug") or "" for t in m.get("tags") or [])
        series = " ".join(s.get("slug") or "" for s in e.get("series") or []) or (e.get("seriesSlug") or "")
        q = m.get("question") or ""
        a = area(f"{tag_text} {series}".strip(), q)
        outs = _list(m.get("outcomes"))
        toks = _list(m.get("clobTokenIds"))
        neg = bool(m.get("negRisk") or e.get("negRisk") or e.get("enableNegRisk"))
        n = int(max(n_known.get(eid, 0), n_new.get(eid, 0), 1))
        closed = bool(m.get("closed"))
        rows.append({
            "market_id": str(m.get("id")), "condition_id": m.get("conditionId"), "question": q,
            "group_item": m.get("groupItemTitle"), "event_id": eid, "event_slug": e.get("slug"),
            "event_title": e.get("title"), "tags": tag_text, "series": series, "area": a,
            "mtype": market_type(q, n, neg, m.get("sportsMarketType"), outs), "neg_risk": neg,
            "neg_risk_other": bool(m.get("negRiskOther")), "n_event_markets": n,
            "sports_type": m.get("sportsMarketType"), "fee_type": m.get("feeType"),
            "fee_rate": fee_rate(m.get("feeType"), a, q), "created_at": _ts(m.get("createdAt")),
            "start_date": _ts(m.get("startDate")), "end_date": _ts(m.get("endDate")),
            "closed_time": _ts(m.get("closedTime")) if closed else pd.NaT, "outcomes": json.dumps(outs),
            "payout_yes": payout_yes(m) if closed else None, "uma_status": m.get("umaResolutionStatus"),
            "archived": bool(m.get("archived")), "volume": float(m.get("volumeNum") or 0.0),
            "token_yes": str(toks[0]) if toks else None, "token_no": str(toks[1]) if len(toks) > 1 else None,
            "labelled": True})
    return pd.DataFrame(rows).drop_duplicates("market_id")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--universe", required=True, help="csv with the market_id of every market the universe reaches")
    a = ap.parse_args()
    meta = pd.read_parquet(a.meta)
    ids = set(pd.read_csv(a.universe, dtype=str)["market_id"])
    have = set(meta.loc[meta["labelled"], "market_id"])
    missing = sorted(ids - have, key=int)
    print(f"{len(ids)} universe markets, {len(missing)} without labels; looking them up on Gamma", flush=True)
    if not missing:
        return
    new = label(lookup(missing), meta)
    print(f"found {len(new)} of {len(missing)}", flush=True)
    if len(new):
        meta = pd.concat([meta[~meta["market_id"].isin(set(new["market_id"]))], new], ignore_index=True)
        for c in ("created_at", "start_date", "end_date", "closed_time"):
            meta[c] = pd.to_datetime(meta[c], utc=True)
        meta.to_parquet(a.meta, index=False)
    still = sorted(set(missing) - set(new["market_id"] if len(new) else []))
    print(f"{len(still)} universe markets still without labels -> {a.meta}")


if __name__ == "__main__":
    main()
