"""The near-doom tier backtest, exactly as pre-registered (doom/backtest/PREREGISTRATION_NEAR.md): João's idea of
accepting "very near world ending" markets due within 3 months for a 30%+ yield, on the 2022-11 to 2026-10 history,
labelled blind to prices and outcomes (near_labels.tsv). Prices, fills and costs as the first backtest (run.py).

Run: python -m doom.backtest.near [--data /mnt/project-files/poly-history]   (needs duckdb; writes near_results.md)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from doom import core
from doom.backtest.run import DATA, DAY, FEES_FROM, FILL_HOUR, LOOKBACK, MIN_USD, day_str, poisson_cdf, tick, ts
from poly import scan

HERE = Path(__file__).resolve().parent
TIER = {"horizon": (1, 90), "hurdle": 0.30, "world_min": 0.90}                  # João: "at most 3 months horizon"
LIVE = {"horizon": core.HORIZON, "hurdle": core.HURDLE, "world_min": core.WORLD_MIN}   # the live doom rule
CAPS = (core.CAP_MARKET, core.CAP_DOOM)        # 25% of NAV a market, 40% a cluster
EVENING_SHARE = 0.5                            # a book buys at most half of what the evening traded
DRAWS = 2000


def load(data: Path) -> tuple[list[dict], int, int]:
    """The labels, and for each market its end, close, payout (to the world side), fee rate and daily prices."""
    import duckdb
    labels = list(csv.DictReader(open(HERE / "near_labels.tsv"), delimiter="\t"))
    ids = [r["market_id"] for r in labels]
    con = duckdb.connect()
    inlist = ",".join(f"'{i}'" for i in ids)
    meta: dict[str, dict] = {i: {"fee_rate": 0.0} for i in ids}
    for mid, end, closed_t, prices, closed, q in con.execute(
            f"""select market_id, end_date, closed_time, outcome_prices, closed, question
                from read_parquet('{data}/markets.parquet') where market_id in ({inlist})""").fetchall():
        p = json.loads(prices) if prices else []
        yes = float(p[0]) if p else None
        payout = None
        if closed and yes is not None:
            payout = 1.0 if yes >= 0.98 else 0.0 if yes <= 0.02 else 0.5 if abs(yes - 0.5) < 0.02 else None
        meta[mid].update(end=ts(end), closed_time=ts(closed_t), payout_yes=payout)
    for mid, end, closed_t, payout, rate in con.execute(
            f"""select market_id, end_date, closed_time, payout_yes, fee_rate
                from read_parquet('{data}/fade_vs_ride/market_labels.parquet') where market_id in ({inlist})""").fetchall():
        m = meta[mid]
        if m.get("end") is None:
            m["end"] = ts(end)
        if m.get("closed_time") is None:
            m["closed_time"] = ts(closed_t)
        if payout is not None and not (isinstance(payout, float) and math.isnan(payout)):
            m["payout_yes"] = float(payout)
        m["fee_rate"] = float(rate or 0.0)
    daily: dict[str, list] = defaultdict(list)
    for row in con.execute(f"""select market_id, day, usd, vwap, vwap_late, usd_late
                               from read_parquet('{data}/daily_market_v2.parquet')
                               where market_id in ({inlist}) order by market_id, day""").fetchall():
        daily[row[0]].append(row[1:])
    first_day, last_day = con.execute(
        f"select min(day), max(day) from read_parquet('{data}/daily_market_v2.parquet')").fetchone()
    markets = []
    for r in labels:
        m = meta[r["market_id"]]
        flip = r["world_side"] == "yes"                     # the world side is the first outcome (Putin vs Wagner)
        pay = m.get("payout_yes")
        markets.append({**r, "end": m.get("end"), "closed_time": m.get("closed_time"), "fee_rate": m["fee_rate"],
                        "paid": None if pay is None else (pay if flip else 1 - pay),
                        "days": prepare(r, m, daily.get(r["market_id"], []), flip)})
    return markets, first_day, last_day


def prepare(r: dict, m: dict, rows: list, flip: bool) -> dict[int, dict]:
    """Per day: the world side's decision price (before 21:00 UTC), its evening fill price (after 21:00), the
    evening's dollars, the full-day mark, and the days to the due date at the fill."""
    end = m.get("end")
    if end is None:
        return {}
    world = (lambda y: y) if flip else (lambda y: 1 - y)
    full = {d: world(v) for d, usd, v, _vl, _ul in rows if usd and usd >= MIN_USD and v is not None}
    out: dict[int, dict] = {}
    for d, usd, vwap, vwap_late, usd_late in rows:
        fill_t = d * DAY + FILL_HOUR * 3600
        due_t = scan.due({"endDate": scan.iso(end), "question": r["question"]}, fill_t)
        early_usd = (usd or 0) - (usd_late or 0)
        if early_usd >= MIN_USD and vwap is not None:
            dec = world((vwap * usd - (vwap_late or 0) * (usd_late or 0)) / early_usd)
        else:
            back = [full[b] for b in range(d - 1, d - 1 - LOOKBACK, -1) if b in full]
            dec = back[0] if back else None
        late = world(vwap_late) if usd_late and usd_late >= MIN_USD and vwap_late is not None else None
        out[d] = {"dec": dec, "late": late, "usd_late": usd_late or 0.0, "mark": full.get(d),
                  "days": (due_t - fill_t) / DAY if due_t else None, "due_t": due_t,
                  "rate": m.get("fee_rate", 0.0) if fill_t >= FEES_FROM.timestamp() else 0.0}
    return out


def gate(world: float, unit: float, days: float, rule: dict) -> bool:
    """core.check with the rule's horizon, floor and hurdle."""
    lo, hi = rule["horizon"]
    return lo <= days <= hi and world >= rule["world_min"] and core.annual_yield(unit, days) >= rule["hurdle"]


def qualifies(x: dict, rule: dict) -> bool:
    if x["dec"] is None or x["days"] is None:
        return False
    return gate(x["dec"], core.cost(min(x["dec"] + tick(x["dec"]), 0.999), x["rate"]), x["days"], rule)


def settle_time(mk: dict, x: dict, last_day: int) -> tuple[float, float | None]:
    """When the market pays and what (to the world side); None when still open at the data's end."""
    if mk["paid"] is not None:
        closed = mk.get("closed_time")
        due_t = x["due_t"] or mk["end"]
        return (closed if closed and closed > x["fill_t"] else due_t + core.LAG_DAYS * DAY), mk["paid"]
    return (last_day + 1) * DAY, None


def fill_price(x: dict, rule: dict, fill: str = "evening") -> float | None:
    """The world side's fill. As registered ("evening"): the evening's VWAP plus a tick. Exploratory checks (addendum
    1): "decision", the decision price plus a tick; "worse", whichever of the two is dearer; "gated", the evening's
    price only if it still clears the rule (the live tool never pays above its max price), else no fill that day."""
    if x["late"] is None:
        return None
    late = min(x["late"] + tick(x["late"]), 0.999)
    if fill == "decision":
        return min(x["dec"] + tick(x["dec"]), 0.999)
    if fill == "worse":
        return max(late, min(x["dec"] + tick(x["dec"]), 0.999))
    if fill == "gated":
        return late if gate(x["late"], core.cost(late, x["rate"]), x["days"], rule) else None
    return late


def first_bet(mk: dict, rule: dict, last_day: int, fill: str = "evening") -> dict | None:
    """$1 on the first evening the market qualifies, held to the end (measure 1)."""
    for d in sorted(mk["days"]):
        x = mk["days"][d]
        if not qualifies(x, rule):
            continue
        world_fill = fill_price(x, rule, fill)
        if world_fill is None:
            continue
        fill_t = d * DAY + FILL_HOUR * 3600
        unit = core.cost(world_fill, x["rate"])
        settle_t, paid = settle_time(mk, {**x, "fill_t": fill_t}, last_day)
        marks = [mk["days"][y]["mark"] for y in sorted(mk["days"])
                 if d < y <= min(last_day, int(settle_t // DAY)) and mk["days"][y]["mark"] is not None]
        if paid is None:                                    # still open: its last price
            paid = marks[-1] if marks else world_fill
            status = "open"
        else:
            status = {1.0: "won", 0.0: "LOST", 0.5: "50-50"}.get(paid, f"paid {paid}")
        return {"market": mk["market_id"], "question": mk["question"], "category": mk["category"],
                "cluster": mk["cluster"], "day": day_str(d), "days": x["days"], "world_dec": x["dec"],
                "unit_cost": unit, "yield_entry": core.annual_yield(unit, x["days"]), "paid": paid, "status": status,
                "ret": paid / unit - 1, "held_days": max((settle_t - fill_t) / DAY, 1.0),
                "worst": (min(marks) / unit - 1) if marks else 0.0, "evening_usd": x["usd_late"],
                "implied": 1 - x["dec"]}
    return None


def summary(bets: list[dict]) -> dict:
    n = len(bets)
    if not n:
        return {"n": 0, "lost": 0, "per_dollar": 0.0, "annual": 0.0, "dollar_days": 0.0, "half": 0, "open": 0}
    profit = sum(b["ret"] for b in bets)
    years = sum(b["held_days"] for b in bets) / 365
    return {"n": n, "lost": sum(b["status"] == "LOST" for b in bets), "half": sum(b["status"] == "50-50" for b in bets),
            "open": sum(b["status"] == "open" for b in bets), "per_dollar": profit / n,
            "annual": profit / years if years else 0.0, "dollar_days": years * 365}


def interval(bets: list[dict], draws: int = DRAWS) -> tuple[float, float]:
    """A 90% interval for the yield a year on deployed money, resampling clusters (one event settles a cluster)."""
    by: dict[str, list] = defaultdict(list)
    for b in bets:
        by[b["cluster"]].append(b)
    keys = sorted(by)
    if not keys:
        return 0.0, 0.0
    rng = random.Random(1)
    vals = []
    for _ in range(draws):
        pick = [b for k in (rng.choice(keys) for _ in keys) for b in by[k]]
        vals.append(summary(pick)["annual"])
    vals.sort()
    return vals[int(0.05 * draws)], vals[int(0.95 * draws) - 1]


def book(markets: list[dict], rule_of, first_day: int, last_day: int, weekly: bool = False,
         caps: tuple[float, float] = CAPS, fill: str = "evening") -> dict:
    """A $100 book (measure 3): every evening (or every Monday) it buys each market that qualifies under its rule,
    soonest due first, up to the caps (at cost), with the cash it has, at most half the evening's dollars; cash
    comes back at settlement. Marked daily at the world side's VWAP."""
    cash = core.NAV0
    pos: dict[str, dict] = {}
    at_cost: dict[str, float] = defaultdict(float)
    by_cluster: dict[str, float] = defaultdict(float)
    mark: dict[str, float] = {}
    peak, worst, invested, done = cash, 0.0, [], []
    live = [mk for mk in markets if rule_of(mk) is not None and mk["days"]]
    by_id = {mk["market_id"]: mk for mk in live}
    for d in range(first_day, last_day + 1):
        for mid in [k for k, p in pos.items() if p["settle_day"] <= d]:
            p = pos.pop(mid)
            cash += p["shares"] * p["paid"]
            at_cost[mid] -= p["cost"]
            by_cluster[p["cluster"]] -= p["cost"]
            done.append({**p, "market": mid, "value": p["shares"] * p["paid"]})
        nav = cash + sum(p["shares"] * mark.get(mid, p["cost"] / p["shares"]) for mid, p in pos.items())
        if not weekly or datetime.fromtimestamp(d * DAY, timezone.utc).weekday() == 0:
            cands = []
            for mk in live:
                x = mk["days"].get(d)
                if x is None or not qualifies(x, rule_of(mk)):
                    continue
                world_fill = fill_price(x, rule_of(mk), fill)
                if world_fill is not None:
                    cands.append((round(x["days"]), -x["usd_late"], mk, x, world_fill))
            for _, _, mk, x, world_fill in sorted(cands, key=lambda c: (c[0], c[1])):
                mid = mk["market_id"]
                room = min(caps[0] * nav - at_cost[mid], caps[1] * nav - by_cluster[mk["cluster"]], cash,
                           EVENING_SHARE * x["usd_late"])
                if room < core.MIN_ORDER:
                    continue
                fill_t = d * DAY + FILL_HOUR * 3600
                unit = core.cost(world_fill, x["rate"])
                if mid not in pos:
                    settle_t, paid = settle_time(mk, {**x, "fill_t": fill_t}, last_day)
                    pos[mid] = {"shares": 0.0, "cost": 0.0, "cluster": mk["cluster"], "category": mk["category"],
                                "question": mk["question"], "settle_day": int(settle_t // DAY) if paid is not None
                                else last_day + 10 ** 6, "paid": paid if paid is not None else 0.0,
                                "open": paid is None, "first": day_str(d)}
                pos[mid]["shares"] += room / unit
                pos[mid]["cost"] += room
                at_cost[mid] += room
                by_cluster[mk["cluster"]] += room
                cash -= room
        for mid in pos:
            x = by_id[mid]["days"].get(d)
            if x and x["mark"] is not None:
                mark[mid] = x["mark"]
        held = sum(p["shares"] * mark.get(mid, p["cost"] / p["shares"]) for mid, p in pos.items())
        nav = cash + held
        peak = max(peak, nav)
        worst = min(worst, nav / peak - 1)
        invested.append(held / nav if nav > 0 else 0.0)
    years = (last_day - first_day + 1) / 365
    still = [{**p, "market": mid, "value": p["shares"] * mark.get(mid, p["cost"] / p["shares"])} for mid, p in pos.items()]
    return {"nav": nav, "cagr": (nav / core.NAV0) ** (1 / years) - 1, "invested": sum(invested) / len(invested),
            "worst": worst, "settled": done, "open": still, "years": years,
            "lost": [p for p in done if p["paid"] == 0.0]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    args = ap.parse_args()
    markets, first_day, last_day = load(args.data)
    out: list[str] = []

    def say(line: str = "") -> None:
        print(line)
        out.append(line)

    near = [mk for mk in markets if mk["label"] == "NEAR"]
    regional = [mk for mk in markets if mk["label"] == "REGIONAL"]
    bets = [b for b in (first_bet(mk, TIER, last_day) for mk in near) if b]
    s = summary(bets)
    resolved = [b for b in bets if b["status"] != "open"]
    lo, hi = interval(bets)
    say(f"# Near-doom tier backtest: results\n\nRun {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC on the history "
        f"{day_str(first_day)} to {day_str(last_day)}, exactly as pre-registered (PREREGISTRATION_NEAR.md). "
        f"{len(near)} NEAR markets, {len(bets)} tier bets (due in 1-90 days, 90c+, 30%+ a year after costs).\n")

    say("## 1. Per bet ($1 each, the first evening it qualifies, held to the end)\n")
    say("| market | question | category | bought | days left | world price → cost | yield if it wins | outcome | "
        "return per $1 | held days | worst mark |")
    say("|---|---|---|---|---|---|---|---|---|---|---|")
    for b in sorted(bets, key=lambda b: b["day"]):
        say(f"| {b['market']} | {b['question']} | {b['category']} | {b['day']} | {b['days']:.0f} | "
            f"{b['world_dec']:.3f} → {b['unit_cost']:.4f} | {b['yield_entry']:.0%} | {b['status']} | "
            f"{b['ret']:+.4f} | {b['held_days']:.0f} | {b['worst']:+.1%} |")
    say(f"\n**The tier: {s['n']} bets, {s['lost']} lost, {s['half']} paid 50-50, {s['open']} open at the data's end; "
        f"{s['per_dollar']:+.2%} per $1 after costs; {s['annual']:.1%} a year on the money deployed** (90% interval, "
        f"clusters resampled: {lo:.1%} to {hi:.1%}). Resolved only: {summary(resolved)['annual']:.1%} a year.")
    say(f"Average yield at entry (if every bet won): {sum(b['yield_entry'] for b in bets) / max(len(bets), 1):.0%} a "
        "year.\n")
    for b in bets:
        if b["status"] == "LOST":
            say(f"- LOST: {b['question']} (bought {b['day']} at {b['unit_cost']:.3f}, {b['days']:.0f} days left)")
    say("\n| category | NEAR markets | bets | lost | per $1 | a year |\n|---|---|---|---|---|---|")
    for cat in sorted({mk["category"] for mk in near}):
        cb = [b for b in bets if b["category"] == cat]
        x = summary(cb)
        say(f"| {cat} | {sum(mk['category'] == cat for mk in near)} | {x['n']} | {x['lost']} | "
            f"{x['per_dollar']:+.2%} | {x['annual']:+.1%} |")
    paid_yes = [mk for mk in near if mk["paid"] == 0.0]
    say(f"\nNEAR markets whose near-doom happened (world side paid 0), bet or not: {len(paid_yes)}.")
    for mk in paid_yes:
        say(f"- {mk['question']} ({mk['category']})")

    say("\n## 2. The theory's test\n")
    implied: dict[str, float] = {}
    hit: dict[str, bool] = {}
    for b in resolved:
        implied[b["cluster"]] = max(implied.get(b["cluster"], 0.0), b["implied"])
        hit[b["cluster"]] = hit.get(b["cluster"], False) or b["status"] == "LOST"
    lam, k = sum(implied.values()), sum(hit.values())
    low = poisson_cdf(k, lam)
    high = 1 - poisson_cdf(k - 1, lam) if k else 1.0
    say(f"{len(implied)} resolved clusters with a bet. The prices at entry implied {lam:.2f} near-dooms (the largest "
        f"implied probability in each cluster, summed); {k} happened. If prices were fair: P(this few or fewer) = "
        f"{low:.2f}, P(this many or more) = {high:.2f}.")
    say("\n| cluster | implied at entry | happened |\n|---|---|---|")
    for c in sorted(implied):
        say(f"| {c} | {implied[c]:.1%} | {'YES' if hit[c] else 'no'} |")

    say("\n## 3. The whole $100\n")
    say("Books from $100, every evening buying what qualifies, soonest due first, up to 25% of NAV a market and 40% "
        "a cluster, at most half the evening's dollars; idle cash earns nothing.\n")
    say("| book | decisions | final NAV | a year | invested on an average day | worst drop | markets | lost |")
    say("|---|---|---|---|---|---|---|---|")
    books = {}
    for name, rule_of in (("DOOM only (live rule)", lambda mk: LIVE if mk["label"] == "DOOM" else None),
                          ("DOOM + the tier", lambda mk: LIVE if mk["label"] == "DOOM" else
                           TIER if mk["label"] == "NEAR" else None),
                          ("the tier only", lambda mk: TIER if mk["label"] == "NEAR" else None)):
        for weekly in (False, True):
            bk = book(markets, rule_of, first_day, last_day, weekly)
            books[(name, weekly)] = bk
            n = len(bk["settled"]) + len(bk["open"])
            say(f"| {name} | {'Mondays' if weekly else 'every evening'} | ${bk['nav']:.2f} | {bk['cagr']:+.1%} | "
                f"{bk['invested']:.0%} | {bk['worst']:+.1%} | {n} | {len(bk['lost'])} |")
    tier_book = books[("DOOM + the tier", False)]
    for p in tier_book["lost"]:
        say(f"- the book lost ${p['cost']:.2f} on {p['question']} (first bought {p['first']})")
    for p in tier_book["open"]:
        say(f"- open at the data's end: {p['question']} (cost ${p['cost']:.2f}, marked ${p['value']:.2f})")

    say("\n## The bar\n")
    a = s["annual"] >= 0.30
    b_ = books[("DOOM + the tier", False)]["nav"] > books[("DOOM only (live rule)", False)]["nav"]
    say(f"(a) The tier's bets realised {s['annual']:.1%} a year on the money deployed (bar 30%): "
        f"{'met' if a else 'NOT met'}. (b) The $100 book with the tier ended at "
        f"${books[('DOOM + the tier', False)]['nav']:.2f} vs ${books[('DOOM only (live rule)', False)]['nav']:.2f} "
        f"for DOOM only: {'met' if b_ else 'NOT met'}. " + ("**PASSED.**" if a and b_ else "**FAILED.**"))

    say("\n## 4. Sensitivity (exploratory: the rule stays)\n")
    say("| variant | bets | lost | per $1 | a year on deployed | $100 book (DOOM + variant) | a year |")
    say("|---|---|---|---|---|---|---|")
    variants = [("as registered", TIER, CAPS)]
    variants += [(f"hurdle {h:.0%}", {**TIER, "hurdle": h}, CAPS) for h in (0.10, 0.50, 1.00)]
    variants += [(f"horizon {h} days", {**TIER, "horizon": (1, h)}, CAPS) for h in (30, 60)]
    variants += [(f"floor {f:.0%}", {**TIER, "world_min": f}, CAPS) for f in (0.85, 0.95)]
    variants += [("caps 10% / 20%", TIER, (0.10, 0.20))]
    for name, rule, caps in variants:
        vb = [b for b in (first_bet(mk, rule, last_day) for mk in near) if b]
        x = summary(vb)
        bk = book(markets, lambda mk, r=rule: LIVE if mk["label"] == "DOOM" else r if mk["label"] == "NEAR" else None,
                  first_day, last_day, False, caps)
        say(f"| {name} | {x['n']} | {x['lost']} | {x['per_dollar']:+.2%} | {x['annual']:+.1%} | ${bk['nav']:.2f} | "
            f"{bk['cagr']:+.1%} |")

    say("\n## 5. Contrast (exploratory): regional wars and incidents under the tier's rule\n")
    rb = [b for b in (first_bet(mk, TIER, last_day) for mk in regional) if b]
    x = summary(rb)
    say(f"{len(regional)} REGIONAL markets, {x['n']} bets, {x['lost']} lost, {x['per_dollar']:+.2%} per $1, "
        f"{x['annual']:+.1%} a year on the money deployed.")
    for b in rb:
        if b["status"] == "LOST":
            say(f"- LOST: {b['question']} (bought {b['day']} at {b['unit_cost']:.3f})")
    addendum(markets, near, first_day, last_day, say)
    (HERE / "near_results.md").write_text("\n".join(out) + "\n")


def addendum(markets: list[dict], near: list[dict], first_day: int, last_day: int, say) -> None:
    """Exploratory checks added 2026-12-09 after the registered run: they do not change the verdict."""
    say("\n## Addendum, 2026-12-09 (exploratory, added after the run; the verdict above stands)\n")
    say("**1. How much the fills matter.** The registered fill is the evening's VWAP plus a tick, which can sit far "
        "from the decision price (No on \"a nuclear weapon detonates by December 31\" was decided at 90.5c and filled "
        "at 82.6c, a +21% bet). The same bets with other fills:\n")
    say("| fill | bets | lost | per $1 | a year on deployed | 90% interval | $100 book (DOOM + tier) | DOOM-only book |")
    say("|---|---|---|---|---|---|---|---|")
    for fill, name in (("evening", "evening VWAP + tick (registered)"), ("decision", "the decision price + tick"),
                       ("worse", "the dearer of the two"), ("gated", "evening, only if it still clears the rule")):
        fb = [b for b in (first_bet(mk, TIER, last_day, fill) for mk in near) if b]
        x = summary(fb)
        lo, hi = interval(fb)
        both = book(markets, lambda mk: LIVE if mk["label"] == "DOOM" else TIER if mk["label"] == "NEAR" else None,
                    first_day, last_day, False, CAPS, fill)
        alone = book(markets, lambda mk: LIVE if mk["label"] == "DOOM" else None, first_day, last_day, False, CAPS,
                     fill)
        say(f"| {name} | {x['n']} | {x['lost']} | {x['per_dollar']:+.2%} | {x['annual']:+.1%} | {lo:+.0%} to "
            f"{hi:+.0%} | ${both['nav']:.2f} ({both['cagr']:+.1%} a year) | ${alone['nav']:.2f} "
            f"({alone['cagr']:+.1%} a year) |")
    say("\n**2. The headline yield against what it earned.** Every NEAR bet the rule takes at a 10% hurdle (due in "
        "1-90 days, 90c+), grouped by its yield at entry (what it pays a year if it wins):\n")
    say("| yield at entry | bets | lost | per $1 | a year on deployed |\n|---|---|---|---|---|")
    fb = [b for b in (first_bet(mk, {**TIER, "hurdle": 0.10}, last_day) for mk in near) if b]
    for lo_, hi_ in ((0.10, 0.30), (0.30, 0.50), (0.50, 1.00), (1.00, float("inf"))):
        g = [b for b in fb if lo_ <= b["yield_entry"] < hi_]
        x = summary(g)
        a_year = f"{x['annual']:+.1%}" if x["dollar_days"] >= 30 else "too short to annualise"
        say(f"| {lo_:.0%} to {'more' if hi_ == float('inf') else f'{hi_:.0%}'} | {x['n']} | {x['lost']} | "
            f"{x['per_dollar']:+.2%} | {a_year} |")


if __name__ == "__main__":
    main()
