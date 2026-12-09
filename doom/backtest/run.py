"""The doomsday backtest, exactly as pre-registered (doom/backtest/PREREGISTRATION.md): the live rule (doom/core.py)
on every DOOM market of the 2022-11 to 2026-10 history, labelled blind to prices and outcomes (labels.tsv).

Run: python -m doom.backtest.run [--data /mnt/project-files/poly-history]   (needs duckdb; writes results.md)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from doom import core

HERE = Path(__file__).resolve().parent
DATA = Path("/mnt/project-files/poly-history")
MIN_USD = 100.0                  # a day (or an evening) with less traded is noise, never a price
LOOKBACK = 3                     # days back the decision price may come from
DECIDE_HOUR, FILL_HOUR = 21, 21  # decide on the fills before 21:00 UTC, fill on the fills after it
FEES_FROM = datetime(2026, 3, 30, tzinfo=timezone.utc)
DAY = 86400


def tick(price: float) -> float:
    """One tick of spread: 0.1c at 96c and up, else 1c."""
    return 0.001 if price >= 0.96 else 0.01


def ts(value) -> float | None:
    if value is None or value == "" or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, datetime):
        return value.timestamp()
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00").replace(" ", "T")).timestamp()
    except ValueError:
        return None


def day_str(d: int) -> str:
    return datetime.fromtimestamp(d * DAY, timezone.utc).strftime("%Y-%m-%d")


def load(data: Path) -> tuple[list[dict], dict, dict, int]:
    import duckdb
    labels = list(csv.DictReader(open(HERE / "labels.tsv"), delimiter="\t"))
    ids = [r["market_id"] for r in labels]
    con = duckdb.connect()
    inlist = ",".join(f"'{i}'" for i in ids)
    meta: dict[str, dict] = {i: {} for i in ids}
    for row in con.execute(f"""select market_id, end_date, closed_time, outcome_prices, closed, fee_type, question
                               from read_parquet('{data}/markets.parquet') where market_id in ({inlist})""").fetchall():
        mid, end, closed_t, prices, closed, fee_type, q = row
        p = json.loads(prices) if prices else []
        yes = float(p[0]) if p else None
        payout = None
        if closed and yes is not None:
            payout = 1.0 if yes >= 0.98 else 0.0 if yes <= 0.02 else 0.5 if abs(yes - 0.5) < 0.02 else None
        meta[mid].update(end=ts(end), closed_time=ts(closed_t), payout=payout, fee_type=fee_type, question=q)
    for row in con.execute(f"""select market_id, end_date, closed_time, payout_yes, fee_rate, area
                               from read_parquet('{data}/fade_vs_ride/market_labels.parquet')
                               where market_id in ({inlist})""").fetchall():
        mid, end, closed_t, payout, rate, area = row
        m = meta[mid]
        m.setdefault("end", ts(end))
        if m.get("end") is None:
            m["end"] = ts(end)
        if m.get("closed_time") is None:
            m["closed_time"] = ts(closed_t)
        if payout is not None and not (isinstance(payout, float) and math.isnan(payout)):
            m["payout"] = float(payout)
        m["fee_rate"] = float(rate or 0.0)
        m["area"] = area
    daily: dict[str, list] = defaultdict(list)
    for row in con.execute(f"""select market_id, day, usd, vwap, vwap_late, usd_late
                               from read_parquet('{data}/daily_market_v2.parquet')
                               where market_id in ({inlist}) order by market_id, day""").fetchall():
        daily[row[0]].append(row[1:])
    last_day = con.execute(f"select max(day) from read_parquet('{data}/daily_market_v2.parquet')").fetchone()[0]
    return labels, meta, daily, last_day


def simulate(mid: str, m: dict, rows: list, last_day: int, hurdle: float = core.HURDLE) -> dict:
    """The rule on one market: the first evening both gates hold, buy the world side (No); hold to the end."""
    end = m.get("end")
    if end is None or not rows:
        return {"market": mid, "bet": False, "why": "no end date or no fills"}
    by_day = {r[0]: r for r in rows}
    full = {d: r[2] for d, r in by_day.items() if r[1] and r[1] >= MIN_USD and r[2] is not None}   # day -> YES vwap
    seen = False
    for d in sorted(by_day):
        _, usd, vwap, vwap_late, usd_late = by_day[d]
        fill_t = d * DAY + FILL_HOUR * 3600
        days = (end - fill_t) / DAY
        if days > core.HORIZON[1]:
            continue
        if days < core.HORIZON[0]:
            break
        seen = True
        early_usd = (usd or 0) - (usd_late or 0)
        if early_usd >= MIN_USD and vwap is not None:
            yes_dec = (vwap * usd - (vwap_late or 0) * (usd_late or 0)) / early_usd
        else:
            back = [full[b] for b in range(d - 1, d - 1 - LOOKBACK, -1) if b in full]
            if not back:
                continue
            yes_dec = back[0]
        world_dec = 1 - yes_dec
        rate = m.get("fee_rate", 0.0) if fill_t >= FEES_FROM.timestamp() else 0.0
        ok, why = core.check(world_dec, core.cost(min(world_dec + tick(world_dec), 0.999), rate), days, hurdle)
        if not ok:
            continue
        if not usd_late or usd_late < MIN_USD or vwap_late is None:
            continue                                         # nobody sold that evening: decide again tomorrow
        world_fill = min(1 - vwap_late + tick(1 - vwap_late), 0.999)
        unit = core.cost(world_fill, rate)
        payout_yes = m.get("payout")
        closed_t = m.get("closed_time")
        if payout_yes is not None:
            paid = 1 - payout_yes
            settle_t = closed_t if closed_t and closed_t > fill_t else end + core.LAG_DAYS * DAY
            status = {1.0: "won", 0.0: "LOST", 0.5: "50-50"}.get(paid, f"paid {paid}")
        else:                                                # still open when the data ends: its last price
            later = [full[x] for x in sorted(full) if x <= last_day]
            paid = 1 - later[-1] if later else world_fill
            settle_t = (last_day + 1) * DAY
            status = "open"
        marks = [1 - full[x] for x in sorted(full) if d < x <= min(last_day, int(settle_t // DAY))]
        held = max((settle_t - fill_t) / DAY, 1.0)
        return {"market": mid, "bet": True, "day": day_str(d), "days_to_end": days, "world_dec": world_dec,
                "world_fill": world_fill, "unit_cost": unit, "fee_rate": rate, "yield_entry": core.annual_yield(unit, days),
                "paid": paid, "status": status, "ret": paid / unit - 1, "held_days": held,
                "worst": (min(marks) / unit - 1) if marks else 0.0, "evening_usd": usd_late,
                "implied": 1 - world_dec}
    return {"market": mid, "bet": False, "why": "never cleared both gates" if seen else "no fills inside the window"}


def poisson_cdf(k: int, lam: float) -> float:
    return sum(math.exp(-lam) * lam ** i / math.factorial(i) for i in range(k + 1))


def summary(bets: list[dict]) -> dict:
    n = len(bets)
    if not n:
        return {"n": 0}
    profit = sum(b["ret"] for b in bets)                     # $1 in each bet
    years = sum(b["held_days"] for b in bets) / 365
    return {"n": n, "lost": sum(b["status"] == "LOST" for b in bets), "half": sum(b["status"] == "50-50" for b in bets),
            "open": sum(b["status"] == "open" for b in bets), "per_dollar": profit / n,
            "annual": profit / years if years else 0.0, "dollar_days": years * 365,
            "worst": min(b["worst"] for b in bets)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    args = ap.parse_args()
    labels, meta, daily, last_day = load(args.data)
    out: list[str] = []

    def say(line: str = "") -> None:
        print(line)
        out.append(line)

    doom = [r for r in labels if r["label"] == "DOOM"]
    res = {r["market_id"]: simulate(r["market_id"], meta[r["market_id"]], daily.get(r["market_id"], []), last_day)
           for r in doom}
    bets = [dict(res[r["market_id"]], cluster=r["cluster"], question=r["question"]) for r in doom
            if res[r["market_id"]]["bet"]]
    say(f"# Doomsday backtest: results\n\nRun {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC on the history to "
        f"{day_str(last_day)}, exactly as pre-registered (PREREGISTRATION.md). {len(doom)} DOOM markets, "
        f"{len(bets)} bets.\n")
    say("## Every DOOM market\n")
    say("| market | question | cluster | bet on | days left | world price → fill (after costs) | yield at entry | "
        "outcome | return per $1 | held days | worst mark |")
    say("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in doom:
        b = res[r["market_id"]]
        m = meta[r["market_id"]]
        if not b["bet"]:
            yes = m.get("payout")
            state = {1.0: "resolved Yes", 0.0: "resolved No", 0.5: "50-50"}.get(yes, "open")
            say(f"| {r['market_id']} | {r['question']} | {r['cluster']} | no bet: {b['why']} | | | | {state} | | | |")
            continue
        say(f"| {r['market_id']} | {r['question']} | {r['cluster']} | {b['day']} | {b['days_to_end']:.0f} | "
            f"{b['world_dec']:.3f} → {b['unit_cost']:.4f} | {b['yield_entry']:.1%} | {b['status']} | "
            f"{b['ret']:+.4f} | {b['held_days']:.0f} | {b['worst']:+.2%} |")

    s = summary(bets)
    resolved = [b for b in bets if b["status"] != "open"]
    sr = summary(resolved)
    say("\n## 1. Losses\n")
    say(f"{s['lost']} of {s['n']} bets lost; {s['half']} paid 50-50; {s['open']} still open when the data ends "
        "(marked at their last price).")
    for b in bets:
        if b["status"] == "LOST":
            say(f"- LOST: {b['market']} {b['question']}")

    say("\n## 2. The theory's test\n")
    clusters: dict[str, float] = {}
    hit: dict[str, bool] = {}
    for b in resolved:
        clusters[b["cluster"]] = max(clusters.get(b["cluster"], 0.0), b["implied"])
        hit[b["cluster"]] = hit.get(b["cluster"], False) or b["status"] == "LOST"
    lam = sum(clusters.values())
    k = sum(hit.values())
    say(f"{len(clusters)} resolved clusters with a bet. The prices at entry implied {lam:.2f} doomsdays in total "
        f"(the largest implied probability in each cluster, summed); {k} happened. If the prices were fair, a count "
        f"this low or lower has probability {poisson_cdf(k, lam):.2f} (Poisson): "
        + ("the prices are not shown to overstate the doom." if poisson_cdf(k, lam) > 0.05 else
           "the prices overstated the doom."))
    say("\n| cluster | implied at entry | happened |\n|---|---|---|")
    for c in sorted(clusters):
        say(f"| {c} | {clusters[c]:.2%} | {'YES' if hit[c] else 'no'} |")

    say("\n## 3. The yield\n")
    for name, x in (("All bets (open ones at their last price)", s), ("Resolved bets only", sr)):
        if x["n"]:
            say(f"- {name}: {x['n']} bets, {x['per_dollar']:+.2%} per $1 after costs, {x['annual']:.1%} a year on "
                f"the money deployed ({x['dollar_days']:.0f} dollar-days per $1 a bet).")
    say(f"- The evening's traded dollars on the fill day (what one evening could absorb): median "
        f"${sorted(b['evening_usd'] for b in bets)[len(bets) // 2]:,.0f}, smallest "
        f"${min(b['evening_usd'] for b in bets):,.0f}." if bets else "- no bets")

    say("\n## 4. The pain\n")
    if bets:
        w = min(bets, key=lambda b: b["worst"])
        say(f"Worst mark-to-market drop of a held bet: {w['worst']:+.2%} ({w['market']} {w['question']}, bought "
            f"{w['day']}).")
        for b in sorted(bets, key=lambda b: b["worst"])[:5]:
            say(f"- {b['worst']:+.2%}: {b['question']} (bought {b['day']} at {b['unit_cost']:.4f})")

    say("\n## Bar\n")
    passed = s["n"] > 0 and s["lost"] == 0 and sr.get("annual", 0) >= core.HURDLE
    say(f"No DOOM market lost: {'yes' if s['lost'] == 0 else 'NO'}. Realised yield after costs on the money deployed "
        f"(resolved bets): {sr.get('annual', 0):.1%} (bar {core.HURDLE:.0%}). "
        + ("**PASSED.**" if passed else "**FAILED.**"))

    say("\n## 5. The contrast (exploratory)\n")
    say("NOT markets with a doomsday headline, by group: how they resolved, and what the same rule would have done "
        "buying their No side (not the test: it shows why the rules decide).\n")
    say("| group | markets | resolved Yes | 50-50 | the same rule's bets | lost | per $1 | a year |")
    say("|---|---|---|---|---|---|---|---|")
    groups: dict[str, list] = defaultdict(list)
    for r in labels:
        if r["label"] == "NOT" and r["contrast"]:
            groups[r["contrast"]].append(r)
    yes_lines = []
    for g in sorted(groups):
        rows = groups[g]
        pays = [meta[r["market_id"]].get("payout") for r in rows]
        sims = [simulate(r["market_id"], meta[r["market_id"]], daily.get(r["market_id"], []), last_day) for r in rows]
        cb = [x for x in sims if x["bet"]]
        cs = summary(cb)
        say(f"| {g} | {len(rows)} | {sum(p == 1.0 for p in pays)} | {sum(p == 0.5 for p in pays)} | {cs['n']} | "
            f"{cs.get('lost', 0)} | {cs.get('per_dollar', 0):+.2%} | {cs.get('annual', 0):+.1%} |")
        for r, p in zip(rows, pays):
            if p in (1.0, 0.5):
                yes_lines.append(f"- {g}: {r['question']} ({'Yes' if p == 1.0 else '50-50'})")
    if yes_lines:
        say("\nThe ones that paid the doom side (Yes or 50-50):\n")
        for line in yes_lines:
            say(line)

    say("\n## Sensitivity (exploratory: the rule stays at 10%)\n")
    say("| hurdle | bets | lost | per $1 | a year |\n|---|---|---|---|---|")
    for h in (0.0, 0.05, 0.10, 0.15, 0.20):
        bb = [simulate(r["market_id"], meta[r["market_id"]], daily.get(r["market_id"], []), last_day, h) for r in doom]
        x = summary([b for b in bb if b["bet"]])
        say(f"| {h:.0%} | {x['n']} | {x.get('lost', 0)} | {x.get('per_dollar', 0):+.2%} | {x.get('annual', 0):.1%} |")
    (HERE / "results.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
