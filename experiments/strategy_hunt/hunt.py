"""Strategy hunt: the shared evaluation (bets, costs, ranges, the $100 account) used by every round.

Bets follow the baseline's rules (experiments/nothing_ever_happens/backtest.py): decided at 21:00 UTC on what is known
then, filled on the evening's fills (else the next day's VWAP), half a tick of spread plus the taker fee from
2026-03-30, held to the end, a bet still open when the data ends valued at its last mark less half the spread.
The $100 account is loss_cutters.account (daily marks, cash-limited, a stake per bet as a share of equity).
"""
from __future__ import annotations

import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nothing_ever_happens"))
import backtest as B  # noqa: E402

HOLD = 20300                     # 2025-07-31: development = decided on or before it, holdout = after
SPORTS = ("Sports", "Esports")
GAMES = ("Match winner", "Spread & total")


def day_str(d: int) -> str:
    return pd.Timestamp(int(d) * 86400, unit="s").strftime("%Y-%m-%d")


class Hunt:
    def __init__(self, w: Path):
        self.w = Path(w)
        p = pd.read_parquet(self.w / "panel.parquet")
        p["fav_side"] = np.where(p.p_dec >= 0.5, "YES", "NO")
        p["p_fav"] = np.where(p.p_dec >= 0.5, p.p_dec, 1.0 - p.p_dec)
        p["p7_fav"] = np.where(p.p_dec >= 0.5, p.p7, 1.0 - p.p7)
        p["mom7"] = p.p_fav - p.p7_fav
        p["hi7_fav"] = np.where(p.p_dec >= 0.5, p.hi7, 1.0 - p.lo7)
        p["nonsport"] = ~p.area.isin(SPORTS)
        p["game"] = p.mtype.isin(GAMES)
        self.p = p
        with open(self.w / "prices.pkl", "rb") as f:
            self.px = pickle.load(f)
        bb = pd.read_parquet(self.w / "baseline_bets.parquet")
        self.base = self.from_baseline(bb)

    # ---------- bets ----------
    @staticmethod
    def from_baseline(bb: pd.DataFrame) -> pd.DataFrame:
        b = bb.rename(columns={"day": "xday", "decide_day": "dday", "payout": "payout_side", "event": "event_id"}).copy()
        b["sleeve"] = "baseline"
        b["payout_yes"] = np.where(b.side == "YES", b.payout_side, 1.0 - b.payout_side)
        return b

    def bets(self, c: pd.DataFrame, key: str = "market_id", lag: int = 0, label: str = "") -> pd.DataFrame:
        """c: panel rows with a 'side' column; the first day each key qualifies and fills becomes a bet."""
        f, fd = ("f0", "f0_day") if lag == 0 else ("f1", "f1_day")
        c = c[c.open_at_dec & c[f].notna() & (c[fd] >= 0) & (c[fd] <= B.LAST_DATA_DAY)]
        c = c.sort_values(["day", "market_id"]).groupby(key, sort=False).head(1).copy()
        c["p"] = np.where(c.side == "YES", c[f], 1.0 - c[f])
        c = c[(c.p > 0.001) & (c.p < 0.999)].copy()
        c["p_dec_side"] = np.where(c.side == "YES", c.p_dec, 1.0 - c.p_dec)
        c["xday"] = c[fd].astype(int)
        c = c.rename(columns={"day": "dday"})
        c["sleeve"] = label
        return self.settle(c)

    @staticmethod
    def settle(b: pd.DataFrame, cost: float = 1.0, maker: bool = False) -> pd.DataFrame:
        b = b.copy()
        b["half_spread"] = np.where((b.p >= 0.04) & (b.p <= 0.96), 0.005, 0.0005)
        if maker:
            b["pe"] = b.p
        else:
            fee = np.where(b.xday >= B.FEE_START_DAY, b.fee, 0.0) * b.p * (1 - b.p)
            b["pe"] = b.p + cost * (b.half_spread + fee)
        b["shares"] = 1.0 / b.pe
        b["payout_side"] = np.where(b.side == "YES", b.payout_yes, 1.0 - b.payout_yes)
        b["resolved"] = b.payout_yes.notna() & b.close_day.notna()
        last = pd.to_numeric(b.last_yes, errors="coerce")
        sell = np.clip(np.where(b.side == "YES", last, 1.0 - last) - b.half_spread.to_numpy(), 0.0, None)
        b["pnl"] = np.where(b.resolved, b.shares * b.payout_side.fillna(0) - 1.0, b.shares * sell - 1.0)
        b["win"] = np.where(b.resolved, (b.payout_side.fillna(0) >= 0.999).astype(float), np.nan)
        b["hold_days"] = np.where(b.resolved, (b.close_day - b.xday).clip(lower=1), (B.TODAY_DAY - b.xday).clip(lower=1))
        return b

    # ---------- statistics ----------
    @staticmethod
    def ci(v: pd.DataFrame, seed: int = 5, n: int = 2000) -> tuple[float, float]:
        if len(v) < 3:
            return (np.nan, np.nan)
        g = v.groupby("event_id").agg(pl=("pnl", "sum"), k=("pnl", "size"))
        pl, k = g.pl.to_numpy(), g.k.to_numpy()
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, len(g), (n, len(g)))
        bs = pl[idx].sum(1) / k[idx].sum(1)
        return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))

    def stats(self, b: pd.DataFrame) -> dict:
        v = b[b.pnl.notna()]
        if len(v) == 0:
            return {"n": 0}
        lo, hi = self.ci(v)
        dev, hol = v[v.dday <= HOLD], v[v.dday > HOLD]
        dlo, dhi = self.ci(dev)
        hlo, hhi = self.ci(hol)
        lost = int((v.resolved & (v.win == 0) & (v.payout_side.sub(0.5).abs() > 1e-9)).sum())
        yrs = pd.to_datetime(v.dday * 86400, unit="s").dt.year
        return {"n": int(len(v)), "events": int(v.event_id.nunique()), "lost": lost, "roi": float(v.pnl.mean()),
                "lo": lo, "hi": hi, "paid": float(v.p.mean()), "hold": float(v.hold_days.mean()),
                "per_month": float(v.pnl.sum() / v.hold_days.sum() * 30.44),
                "dev_n": int(len(dev)), "dev": float(dev.pnl.mean()) if len(dev) else np.nan, "dev_lo": dlo, "dev_hi": dhi,
                "hold_n": int(len(hol)), "hold_": float(hol.pnl.mean()) if len(hol) else np.nan, "hold_lo": hlo, "hold_hi": hhi,
                "years": {int(y): (round(float(g.pnl.mean()), 4), int(len(g))) for y, g in v.groupby(yrs)}}

    @staticmethod
    def fmt(label: str, s: dict, w: int = 34) -> str:
        if not s.get("n"):
            return f"{label:<{w}s} no bets"
        yrs = " ".join(f"{y % 100:02d}:{100 * m:+5.1f}({n})" for y, (m, n) in sorted(s["years"].items()))
        return (f"{label:<{w}s} {s['n']:5d} bets {s['events']:5d} ev lost {s['lost']:4d} paid {100 * s['paid']:4.1f}c "
                f"{100 * s['roi']:+5.2f}c [{100 * s['lo']:+5.2f},{100 * s['hi']:+5.2f}] held {s['hold']:3.0f}d "
                f"{100 * s['per_month']:+4.1f}%/mo | dev {100 * s['dev']:+5.2f}c [{100 * s['dev_lo']:+5.2f},{100 * s['dev_hi']:+5.2f}] "
                f"n={s['dev_n']} | hold {100 * s['hold_']:+5.2f}c [{100 * s['hold_lo']:+5.2f},{100 * s['hold_hi']:+5.2f}] "
                f"n={s['hold_n']} | {yrs}")

    # ---------- the $100 account ----------
    def series(self, mid: str, d0: int, d1: int) -> np.ndarray:
        out = np.full(d1 - d0 + 1, np.nan)
        s = self.px.get(mid)
        if s is None:
            return out
        idx = np.searchsorted(s["day"], np.arange(d0, d1 + 1), side="right") - 1
        ok = idx >= 0
        out[ok] = s["px"][idx[ok]]
        return out

    def paths(self, b: pd.DataFrame) -> list:
        out = []
        for r in b.itertuples():
            last = int(r.close_day) if r.resolved else B.TODAY_DAY
            last = max(last, int(r.xday))
            ys = self.series(r.market_id, int(r.xday), last)
            sp = ys if r.side == "YES" else 1.0 - ys
            sp = pd.Series(sp).ffill().fillna(r.p).to_numpy()
            v = sp / r.pe
            if r.resolved:
                v[-1] = r.payout_side / r.pe
            out.append((int(r.xday), last, v, bool(r.resolved)))
        return out

    def account(self, b: pd.DataFrame, frac: float = 0.05, t0: int | None = None, t1: int = B.TODAY_DAY,
                sort=("xday", "unit", "market_id")) -> pd.DataFrame:
        b = b.copy()
        if "unit" not in b:
            b["unit"] = b.market_id
        b = b.sort_values(list(sort)).reset_index(drop=True)
        fr = b.frac.to_numpy() if "frac" in b else np.full(len(b), frac)
        P = self.paths(b)
        by_day = defaultdict(list)
        for i, (e, _, _, _) in enumerate(P):
            by_day[e].append(i)
        cash, opened, rows = 100.0, {}, []
        start = t0 if t0 is not None else min(by_day)
        for t in range(start, t1 + 1):
            val = 0.0
            for i in list(opened):
                e, l, v, res = P[i]
                if res and t >= l:
                    cash += opened.pop(i) * v[-1]
                    continue
                val += opened[i] * v[min(t - e, len(v) - 1)]
            eq = cash + val
            for i in by_day.get(t, []):
                stake = min(fr[i] * eq, cash)
                if stake < 0.01:
                    continue
                cash -= stake
                opened[i] = stake
                val += stake * P[i][2][0]
            rows.append((t, cash + val, cash, len(opened)))
        return pd.DataFrame(rows, columns=["day", "equity", "cash", "open"])

    @staticmethod
    def money(a: pd.DataFrame) -> dict:
        e = a.equity.to_numpy()
        dd = e / np.maximum.accumulate(e) - 1
        eq = pd.Series(e, index=pd.to_datetime(a.day * 86400, unit="s"))
        idle = float((a.cash / a.equity).mean())
        return {"end": round(float(e[-1]), 1), "max_dd": round(float(dd.min()), 4), "idle": round(idle, 3),
                "year_end": {int(y): round(float(x), 1) for y, x in eq.groupby(eq.index.year).last().items()}}

    @staticmethod
    def fmt_money(label: str, m: dict, w: int = 34) -> str:
        ye = " ".join(f"{y}:${x:.0f}" for y, x in m["year_end"].items())
        return f"{label:<{w}s} $100 -> ${m['end']:7.1f} worst {100 * m['max_dd']:+6.1f}% cash idle {100 * m['idle']:3.0f}% | {ye}"

    def combine(self, sleeve: pd.DataFrame, frac: float = 0.05, base_scale: float = 1.0) -> pd.DataFrame:
        """The baseline (10% Yes / 5% No, times base_scale) plus a sleeve at `frac`, skipping sleeve bets on markets
        the baseline already bets."""
        bb = self.base.copy()
        bb["frac"] = bb.frac * base_scale
        s = sleeve[~sleeve.market_id.isin(set(bb.market_id))].copy()
        s["frac"] = frac
        s["unit"] = "S:" + s.market_id
        cols = ["unit", "market_id", "side", "xday", "dday", "p", "pe", "payout_side", "resolved", "close_day",
                "pnl", "frac", "event_id", "sleeve"]
        return pd.concat([bb[cols], s[cols]], ignore_index=True)
