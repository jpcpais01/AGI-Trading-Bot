"""The doomsday strategy's rules: pure arithmetic, no I/O (doom/README.md).

The bet: in a market whose losing outcome for us can only happen in a world-scale catastrophe, buy the side that pays
when the world goes on, and hold it to the end. These rules decide whether a price is worth taking, and how much.
The backtest (doom/backtest/run.py) runs the same functions on the 2022-2026 history.
"""
from __future__ import annotations

HURDLE = 0.10        # the annualised yield after costs must reach 10% (João, 2026-12-08: "if it's like 99.7, then
                     # it's not worth ... unless it's ending soon"): about twice a T-bill (4.3%), for the rules risk,
                     # the venue risk and the money being locked until the end
WORLD_MIN = 0.90     # the world side costs 90c or more: the doom is priced at 10% or less, the tail where the
                     # long-shot bias lives (PR 77). A doom priced higher is a live risk, not a tail
HORIZON = (1, 183)   # days to the due date: a day out to six months (João: "at most like 6 months"), soonest first
LAG_DAYS = 2         # days the venue takes to resolve and pay after the due date, counted in every yield
CAP_MARKET = 0.25    # at most a quarter of NAV in one market: what a misread rule or an oracle accident can cost
CAP_DOOM = 0.40      # at most 40% of NAV on one doomsday: markets that one event would settle together
MIN_ORDER = 1.0      # dollars: the smallest buy worth placing
NAV0 = 100.0         # the paper account starts with $100

DOOMS = ("(a) a nuclear weapon used in war", "(b) a great-power war or the invasion that starts one",
         "(c) civil war in the US, Russia or China", "(d) the end of the world itself")


def fee(price: float, rate: float = 0.0, exponent: float = 1.0) -> float:
    """Polymarket's taker fee per share: rate x (p x (1 - p)) ^ exponent (geopolitics markets pay none)."""
    if rate <= 0:
        return 0.0
    return rate * (price * (1 - price)) ** exponent


def cost(price: float, rate: float = 0.0, exponent: float = 1.0) -> float:
    """What one share costs, fee included."""
    return price + fee(price, rate, exponent)


def annual_yield(unit_cost: float, days: float) -> float:
    """Simple annualised yield of a share bought at `unit_cost` that pays $1 `days` from now, plus the venue's lag."""
    return (1 / unit_cost - 1) * 365 / max(days + LAG_DAYS, 1e-9)


def max_price(days: float, rate: float = 0.0, exponent: float = 1.0, hurdle: float = HURDLE) -> float:
    """The highest price per share (before the fee) whose yield after costs still reaches the hurdle."""
    target = 1 / (1 + hurdle * (days + LAG_DAYS) / 365)        # the highest cost per share that clears it
    lo, hi = 0.0, target
    for _ in range(60):                                       # cost(p) rises with p on [0, 1): bisect
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cost(mid, rate, exponent) <= target else (lo, mid)
    return lo


def check(world_price: float, unit_cost: float, days: float, hurdle: float = HURDLE) -> tuple[bool, str]:
    """Whether a world side at `world_price` (costing `unit_cost` a share after fees), due in `days`, is worth buying."""
    if days < HORIZON[0]:
        return False, "due in under a day"
    if days > HORIZON[1]:
        return False, f"due in {days:.0f} days, past the {HORIZON[1]}-day horizon"
    if world_price < WORLD_MIN:
        return False, f"the doom is priced at {1 - world_price:.1%}: a live risk, not a tail"
    y = annual_yield(unit_cost, days)
    if y < hurdle:
        return False, f"{y:.1%} a year after costs, under the {hurdle:.0%} hurdle"
    return True, f"{y:.1%} a year after costs"


def walk(asks: list[tuple[float, float]], dollars: float, limit: float, rate: float = 0.0,
         exponent: float = 1.0) -> dict:
    """Buy up to `dollars` (fees included) from the asks, cheapest first, never above `limit` a share.
    `asks` are (price, shares) levels. Returns the shares, the dollars spent, the average cost per share (fee
    included), the average price, the fee paid and the last price touched."""
    shares = spent = paid_fee = 0.0
    last = None
    for price, size in sorted(asks):
        if price > limit + 1e-12 or spent >= dollars - 1e-9:
            break
        unit = cost(price, rate, exponent)
        take = min(size, (dollars - spent) / unit)
        if take <= 0:
            break
        shares += take
        spent += take * unit
        paid_fee += take * fee(price, rate, exponent)
        last = price
    return {"shares": shares, "spent": spent, "unit_cost": spent / shares if shares else None,
            "avg_price": (spent - paid_fee) / shares if shares else None, "fee": paid_fee, "last": last}


def allocate(candidates: list[dict], nav: float, cash: float, held: dict[str, float],
             held_doom: dict[str, float]) -> list[tuple[dict, float]]:
    """Dollars for each candidate that passed `check`, soonest due first, then the deepest book (João: "think first
    about the best ones, like the highest liquidity, the sooner to end ones"): each up to the market and doomsday
    caps and the cash left. A candidate is a dict with `market`, `doom`, `days` and `depth` (dollars on offer
    under its max price). `held` and `held_doom` are the dollars already at cost in each market and doomsday."""
    held, held_doom = dict(held), dict(held_doom)
    out = []
    for c in sorted(candidates, key=lambda c: (round(c["days"]), -c.get("depth", 0.0))):
        room = min(CAP_MARKET * nav - held.get(c["market"], 0.0), CAP_DOOM * nav - held_doom.get(c["doom"], 0.0),
                   cash, c.get("depth", float("inf")))
        if room < MIN_ORDER:
            continue
        out.append((c, room))
        cash -= room
        held[c["market"]] = held.get(c["market"], 0.0) + room
        held_doom[c["doom"]] = held_doom.get(c["doom"], 0.0) + room
    return out
