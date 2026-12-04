"""Round 10: pre-game sports favourites (PREREGISTRATION.md, round 10).

The panel only sees a game after it is played (its volume enters the top-300 ranking later), so this round takes the
metadata of every market from the Hugging Face dataset (markets.parquet, the fills' revision), keeps the main match
market of each two-way game, and prices it on the day before the game from daily_market_v2.

Usage: python -I sports.py W        (W holds the usual work files; W/sports/hf_dated.parquet is made by --fetch)
       python -I sports.py W --fetch
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "nothing_ever_happens"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import backtest as B  # noqa: E402
from hunt import Hunt, HOLD  # noqa: E402
from portfolio import two_sleeves  # noqa: E402

REV = "73bc1adc43b05709d2cde3bf41ef4111eda3f4fc"
HF = f"https://huggingface.co/datasets/SII-WANGZJ/Polymarket_data/resolve/{REV}/markets.parquet"
DAILY = "/mnt/project-files/poly-history/daily_market_v2.parquet"
MAIN = re.compile(r"^([a-z0-9]+)-([a-z0-9]+)-([a-z0-9]+)-(\d{4}-\d{2}-\d{2})$")
FAMILY = {**{k: "US pro" for k in ("nba", "nfl", "mlb", "nhl", "wnba")},
          **{k: "US college" for k in ("cbb", "cfb", "cwbb")},
          **{k: "tennis" for k in ("atp", "wta", "itf")},
          **{k: "esports" for k in ("cs2", "lol", "dota2", "val", "mlbb", "r6siege", "sc2", "codmw", "rl", "ow", "hok")}}
SPORTS_FEE = 0.05


def fetch(w: Path) -> None:
    (w / "sports").mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=8; SET http_retry_wait_ms=2000;")
    con.execute(f"""COPY (SELECT id, question, slug, answer1, answer2, outcome_prices, volume, event_id, event_slug,
        event_title, created_at, end_date, closed, neg_risk FROM read_parquet('{HF}')
        WHERE regexp_matches(slug, '-[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}')) TO '{w}/sports/hf_dated.parquet' (FORMAT parquet)""")


def games(w: Path) -> pd.DataFrame:
    m = pd.read_parquet(w / "sports/hf_dated.parquet")
    g = m.slug.str.extract(MAIN)
    m = m[g[0].notna()].copy()
    g = g[g[0].notna()]
    m["league"], m["date"] = g[0], g[3]
    bad = {"Yes", "No", "Up", "Down", "Over", "Under"}
    m = m[m.answer1.notna() & m.answer2.notna() & ~m.answer1.isin(bad) & ~m.answer2.isin(bad)]
    op = m.outcome_prices.fillna("").str.findall(r"[0-9.]+")
    y = op.map(lambda v: float(v[0]) if len(v) == 2 else np.nan)
    n = op.map(lambda v: float(v[1]) if len(v) == 2 else np.nan)
    m["payout_yes"] = np.where((y == 1) & (n == 0), 1.0, np.where((y == 0) & (n == 1), 0.0, np.nan))
    m = m[m.payout_yes.notna()].copy()
    m["slug_day"] = (pd.to_datetime(m.date, format="%Y-%m-%d") - pd.Timestamp("1970-01-01")).dt.days
    e = pd.to_datetime(m.end_date, utc=True)
    es = (e - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    eday = np.floor(es / 86400)
    start = np.where(eday == m.slug_day, es, np.where(eday - 7 == m.slug_day, es - 7 * 86400, np.nan))
    m["start_ts"] = start
    m["family"] = m.league.map(FAMILY).fillna("other")
    m = m.rename(columns={"id": "market_id"})
    m["market_id"] = m.market_id.astype(str)
    return m.drop_duplicates("market_id").reset_index(drop=True)


def daily_for(ids: list[str], d0: int, d1: int) -> pd.DataFrame:
    con = duckdb.connect()
    con.register("ids", pd.DataFrame({"market_id": ids}))
    return con.execute(f"""SELECT d.market_id, d.day, d.usd, d.vwap, d.vwap_late, d.usd_late
        FROM read_parquet('{DAILY}') d JOIN ids USING (market_id) WHERE d.day BETWEEN {d0} AND {d1}""").df()


def decide(gm: pd.DataFrame, dm: pd.DataFrame, lead: int) -> pd.DataFrame:
    """Decision and fill on the day `lead` days before the slug's date."""
    gm = gm.assign(dday=gm.slug_day - lead)
    dm = dm.copy()
    dm["usd_late"] = dm.usd_late.fillna(0.0)
    dm["usd_e"] = dm.usd - dm.usd_late
    dm["vwap_e"] = (dm.vwap * dm.usd - dm.vwap_late.fillna(0) * dm.usd_late) / dm.usd_e.where(dm.usd_e > 0)
    x = gm[["market_id", "dday"]].merge(dm, on="market_id")
    same = x[x.day == x.dday].set_index("market_id")
    prev = x[(x.day < x.dday) & (x.day >= x.dday - 3) & (x.usd >= 100)].sort_values("day").groupby("market_id").last()
    out = gm.set_index("market_id")
    early_ok = same.usd_e >= 100
    p_dec = same.vwap_e.where(early_ok)
    p_dec = p_dec.reindex(out.index).fillna(prev.vwap.reindex(out.index))
    fill = same.vwap_late.where(same.usd_late >= 100).reindex(out.index)
    out["p_dec"], out["fill"] = p_dec, fill
    out = out[out.p_dec.notna() & out.fill.notna()].reset_index()
    # drop games that start before the fill evening is over
    out = out[~(out.start_ts < (out.dday + 1) * 86400)]
    return out


def bets(d: pd.DataFrame, lo: float, hi: float, fav: bool) -> pd.DataFrame:
    p_fav = np.maximum(d.p_dec, 1 - d.p_dec)
    yes_fav = d.p_dec >= 0.5
    if fav:
        sel = (p_fav >= lo) & (p_fav < hi)
        side = np.where(yes_fav, "YES", "NO")
    else:
        p_dog = 1 - p_fav
        sel = (p_dog >= lo) & (p_dog < hi)
        side = np.where(yes_fav, "NO", "YES")
    b = d[sel].copy()
    b["side"] = side[sel.to_numpy()]
    b["p"] = np.where(b.side == "YES", b.fill, 1 - b.fill)
    b = b[(b.p > 0.005) & (b.p < 0.995)].copy()
    b["xday"] = b.dday
    b["half_spread"] = np.where((b.p >= 0.04) & (b.p <= 0.96), 0.005, 0.0005)
    b["fee"] = SPORTS_FEE
    feec = np.where(b.xday >= B.FEE_START_DAY, b.fee, 0.0) * b.p * (1 - b.p)
    b["pe"] = b.p + b.half_spread + feec
    b["payout_side"] = np.where(b.side == "YES", b.payout_yes, 1 - b.payout_yes)
    b["resolved"] = True
    b["close_day"] = b.slug_day + 1
    b["pnl"] = b.payout_side / b.pe - 1
    b["win"] = (b.payout_side >= 0.999).astype(float)
    b["hold_days"] = (b.close_day - b.xday).clip(lower=1)
    return b


def main() -> int:
    w = Path(sys.argv[1])
    if "--fetch" in sys.argv:
        fetch(w)
    gm = games(w)
    print(f"two-way main match markets resolved 1/0: {len(gm)} ({gm.slug_day.min()}..{gm.slug_day.max()})")
    print(gm.family.value_counts().to_string())
    dm = daily_for(gm.market_id.tolist(), int(gm.slug_day.min()) - 6, int(gm.slug_day.max()))
    h = Hunt(w)
    rows = {}
    for lead in (1, 2):
        d = decide(gm, dm, lead)
        print(f"\npriced {lead} day(s) before the game: {len(d)} games")
        for lab, lo, hi, fav in (("S1 favourite 70-95c", 0.70, 0.95, True), ("S2 favourite 55-70c", 0.55, 0.70, True),
                                 ("S3 underdog 5-30c", 0.05, 0.30, False)):
            if lead == 2 and not lab.startswith("S1"):
                continue
            b = bets(d, lo, hi, fav)
            rows[(lab, lead)] = b
            print(h.fmt(f"{lab} (lead {lead})", h.stats(b), 32))
            if lead == 1:
                for fam, g in b.groupby("family"):
                    print("   " + h.fmt(fam, h.stats(g), 29))
    s1 = rows[("S1 favourite 70-95c", 1)]
    print("\nS1 by price band")
    for lo, hi in ((0.70, 0.80), (0.80, 0.90), (0.90, 0.95)):
        g = s1[(s1.p >= lo) & (s1.p < hi)]
        print("   " + h.fmt(f"{100 * lo:.0f}-{100 * hi:.0f}c", h.stats(g), 29))
    print("\nS1 with costs doubled")
    s1d = s1.copy()
    s1d["pe"] = s1d.p + 2 * (s1d.pe - s1d.p)
    s1d["pnl"] = s1d.payout_side / s1d.pe - 1
    print("   " + h.fmt("costs x2", h.stats(s1d), 29))
    print("\nS1 as a sleeve next to the crowd rule (sold to fund it)")
    for f in (0.02, 0.05):
        a, st = two_sleeves(h, h.base, s1, f)
        ah, _ = two_sleeves(h, h.base[h.base.dday > HOLD], s1[s1.dday > HOLD], f, t0=HOLD + 1)
        print("   " + h.fmt_money(f"crowd rule + S1 at {100 * f:.0f}% (sold {st['sold']})", h.money(a), 41)
              + " | holdout " + h.fmt_money("", h.money(ah), 0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
