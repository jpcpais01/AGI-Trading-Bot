"""Phase 2 arithmetic: the blend, the fee, the price band, the stake and the caps (design section 8). No I/O.

Prices are per share of the token we buy, in dollars (a share pays $1 if its side wins). Every decision is made
on the side the council favours: YES when the blend sits above the YES mid, NO otherwise, with the NO book read
as the mirror of the YES book (NO bid = 1 - YES ask).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from . import config as C

EPS = 1e-9


def clamp(p: float, lo: float = 0.001, hi: float = 0.999) -> float:
    return min(hi, max(lo, p))


def logit(p: float) -> float:
    p = clamp(p)
    return math.log(p / (1 - p))


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def blend(q_informed: float, p_market: float, w: float = C.BLEND_W) -> float:
    """logit(q) = w * logit(q_informed) + (1 - w) * logit(p): our number, shrunk toward the market's."""
    return sigmoid(w * logit(q_informed) + (1 - w) * logit(p_market))


def taker_fee(price: float, rate: float, exponent: float = 1.0) -> float:
    """Polymarket's taker fee per share: rate * (p * (1 - p)) ** exponent. Makers pay nothing."""
    if rate <= 0:
        return 0.0
    return rate * (price * (1 - price)) ** exponent


def on_tick(price: float, tick: float) -> float:
    return round(round(price / tick) * tick, 6)


@dataclass
class Quote:
    """The YES token's book at the reveal, and the market's order rules."""
    bid: float
    ask: float
    tick: float = 0.01
    min_size: float = 5.0      # shares (the CLOB book's min_order_size; the first live order confirms the unit)
    fee_rate: float = 0.0
    fee_exp: float = 1.0

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2

    @property
    def spread(self) -> float:
        return self.ask - self.bid

    def of(self, side: str) -> tuple[float, float]:
        """(bid, ask) of the side's token."""
        return (self.bid, self.ask) if side == "YES" else (1 - self.ask, 1 - self.bid)


RECYCLABLE = (f"{C.CAP_DEPLOYED:.0%} deployed", "cash")   # the caps that selling a held bet frees


@dataclass
class Book:
    """What the account holds, at cost."""
    nav: float
    cash: float
    exposure: dict = field(default_factory=dict)   # market id -> dollars at cost
    groups: dict = field(default_factory=dict)     # event, tournament or person -> dollars at cost
    catalyst: float = 0.0                          # all catalyst trades together
    positions: int = 0
    day_left: float | None = None                  # live: what the server's 24-hour buying limit still allows
    order_max: float | None = None                 # live: the server's largest single order

    @property
    def deployed(self) -> float:
        return sum(self.exposure.values())


@dataclass
class Plan:
    ok: bool
    reason: str
    side: str = ""
    price: float = 0.0       # the order's limit price
    shares: float = 0.0
    notional: float = 0.0    # dollars at cost, fee included
    maker: bool = True
    fee: float = 0.0         # per share
    q: float = 0.0           # our probability that this side wins (the blend)
    mid: float = 0.0         # this side's mid at the reveal
    gap: float = 0.0         # q - mid
    cost: float = 0.0        # per share: getting in, plus getting out for a catalyst
    net: float = 0.0         # expected profit per share after costs
    kelly: float = 0.0       # full Kelly, as a fraction of NAV
    stake: float = 0.0       # dollars: to win TO_WIN of NAV, at most quarter-Kelly, halved on a split council, in caps
    wins: float = 0.0        # dollars the bet pays over its cost if its side wins
    take_why: str = ""       # a resting bid: why buying at the ask did not clear the bar
    want: float = 0.0        # dollars the stake would be if cash and the deployed cap were free (the rest still bind)
    room: float = 0.0        # dollars all the caps leave
    binding: str = ""        # the cap that binds

    def as_dict(self) -> dict:
        return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in asdict(self).items()}


def room(book: Book, market: str, group: str | None, catalyst: bool, cash: bool = True) -> tuple[float, str]:
    """Dollars the caps still allow in this market, and the cap that binds. `cash=False` leaves out the two caps that
    selling a held bet frees (the cash and the deployed cap): what a bet could have once `recycle` has sold for it."""
    nav = book.nav
    rooms = [(C.CAP_MARKET * nav - book.exposure.get(market, 0.0), f"{C.CAP_MARKET:.0%} in one market")]
    if cash:
        rooms += [(C.CAP_DEPLOYED * nav - book.deployed, RECYCLABLE[0]), (book.cash, RECYCLABLE[1])]
    if group:
        rooms.append((C.CAP_GROUP * nav - book.groups.get(group, 0.0), f"{C.CAP_GROUP:.0%} in one group"))
    if catalyst:
        rooms.append((C.CAP_CATALYST * nav - book.catalyst, f"{C.CAP_CATALYST:.0%} in catalyst trades"))
    if book.day_left is not None:
        rooms.append((book.day_left, "the server's 24-hour buying limit"))
    if book.order_max is not None:
        rooms.append((book.order_max, "the server's order limit"))
    dollars, why = min(rooms, key=lambda r: r[0])
    return max(0.0, dollars), why


def plan(q: float, quote: Quote, book: Book, market: str, group: str | None = None, kind: str = "hold",
         seat_spread: float = 0.0, taker: bool = False, days: float | None = None) -> Plan:
    """Size one entry. `q` is the blended probability of YES (for a catalyst: the expected exit price of YES);
    `days` the days left to the market's due date (None: not checked).

    A maker rests one tick inside the spread (or joins the bid when the spread is one tick); a taker lifts the ask.
    The edge is measured from the mid for a maker (no credit for the spread it earns: fills come when the price
    moves against us) and from the ask plus the fee for a taker. A catalyst also pays to get out: half the spread
    and the taker fee. We buy only in a market due within DAYS_BAND's 30 days, only a side the market prices inside
    SIDE_PRICE_BAND (75-95c) and the blend rates higher still (João, 2026-12-07), and only if the expected profit is
    at least MIN_EDGE a share and the gap to the mid at least COST_MULTIPLE times the cost. The stake wins TO_WIN of
    NAV if the side wins (João: "so that the profit, it's always like similar"), never more than quarter-Kelly.
    """
    if not (0 < quote.bid < quote.ask < 1):
        return Plan(False, "no two-sided book")
    if abs(q - quote.mid) < EPS:
        return Plan(False, "no gap: the blend sits on the mid")
    side = "YES" if q > quote.mid else "NO"
    q_s = q if side == "YES" else 1 - q
    bid, ask = quote.of(side)
    mid = (bid + ask) / 2
    if quote.spread > C.MAX_SPREAD_MAKE + EPS:          # a book this wide is not a price, to buy at or to rest in
        return Plan(False, f"spread {quote.spread * 100:.1f} points: over the {C.MAX_SPREAD_MAKE * 100:.0f}-point "
                           f"limit", side=side)
    if days is not None and days > C.DAYS_BAND[1] + EPS:  # João, 2026-12-07: "at most 1 month away"
        return Plan(False, f"due in {days:.0f} days: past the {C.DAYS_BAND[1]:g}-day limit", side=side)
    lo, hi = C.SIDE_PRICE_BAND                          # João, 2026-12-07: "first it has to be between 75 and 95"
    if not lo - EPS <= mid <= hi + EPS:
        return Plan(False, f"our {side} is priced {mid * 100:.1f}c: outside the {lo * 100:.0f}-{hi * 100:.0f}c band",
                    side=side, q=q_s, mid=mid, gap=q_s - mid)
    if taker:
        price, fee = ask, taker_fee(ask, quote.fee_rate, quote.fee_exp)
    else:
        price = bid + quote.tick if ask - bid > quote.tick + EPS else bid
        fee = 0.0
    price = on_tick(price, quote.tick)
    basis = max(price, mid) + fee
    exit_cost = (quote.spread / 2 + taker_fee(mid, quote.fee_rate, quote.fee_exp)) if kind == "catalyst" else 0.0
    gap, cost = q_s - mid, (basis - mid) + exit_cost
    net = q_s - basis - exit_cost
    p = Plan(False, "", side=side, price=price, maker=not taker, fee=fee, q=q_s, mid=mid, gap=gap, cost=cost, net=net)
    if net < C.MIN_EDGE - EPS:
        p.reason = f"edge {net * 100:.1f} points after costs: under the {C.MIN_EDGE * 100:.0f}-point minimum"
        return p
    if gap < C.COST_MULTIPLE * cost - EPS:
        p.reason = f"gap {gap * 100:.1f} points is under {C.COST_MULTIPLE:g}x the {cost * 100:.1f}-point cost"
        return p
    p.kelly = net / (1 - basis)
    # to win TO_WIN of NAV: a share bought at `basis` wins 1 - basis, so the stake is TO_WIN * NAV * basis / (1 - basis)
    # (3% of NAV at 75c, 7.3% at 88c). Past the 4-point bar it always sits under quarter-Kelly, which stays as a cap.
    stake = min(C.TO_WIN * book.nav * basis / (1 - basis), C.KELLY_FRACTION * p.kelly * book.nav)
    if seat_spread > C.WIDE_SPREAD + EPS:
        stake /= 2
    if market not in book.exposure and book.positions >= C.CAP_POSITIONS:
        p.reason = f"{C.CAP_POSITIONS} positions already open"
        return p
    free, binding = room(book, market, group, kind == "catalyst")
    p.want, p.room, p.binding = min(stake, room(book, market, group, kind == "catalyst", cash=False)[0]), free, binding
    unit = price + fee
    minimum = max(quote.min_size * unit, C.MIN_NOTIONAL if taker else 0.0)
    size = min(stake, free)
    if size < minimum - EPS:
        if minimum <= 2 * stake + EPS and minimum <= free + EPS:
            size = minimum            # rounding up to the minimum: at most twice the stake, so at most half-Kelly
        else:
            why = f"the caps ({binding}) leave ${free:.2f}" if free < stake else f"the stake is ${stake:.2f}"
            p.reason = f"{why}, under the ${minimum:.2f} minimum order"
            p.stake = stake
            return p
    shares = math.floor(size / unit * 100 + 1e-6) / 100
    shares = max(shares, quote.min_size) if size >= minimum - EPS else shares
    p.ok, p.shares, p.stake = True, shares, size
    p.notional = shares * unit
    p.wins = shares * (1 - unit)
    p.reason = f"{'maker' if not taker else 'taker'} {side} {shares:g} @ {price:.4g}"
    if size < stake - EPS:
        p.reason += f" (capped by {binding})"
    return p


def entry(q: float, quote: Quote, book: Book, market: str, group: str | None = None, kind: str = "hold",
          seat_spread: float = 0.0, how: str = "best", days: float | None = None) -> Plan:
    """The order for a new or added position (João, 2026-12-04: "stop waiting for things to fill. If the market
    order possible right now still has a very good edge from what we think the real odd is, then just put it").

    "best" buys at the ask now when the edge there, after the fee, clears the same bar as any trade; when it does
    not, a maker bid one tick inside the spread may still clear it (measured from the mid) and rests instead.
    "take" buys at the ask or passes; "make" only rests a bid (the design before 2026-12-04).
    """
    args = dict(group=group, kind=kind, seat_spread=seat_spread, days=days)
    if how == "make":
        return plan(q, quote, book, market, taker=False, **args)
    take = plan(q, quote, book, market, taker=True, **args)
    if take.ok or how == "take":
        return take
    rest = plan(q, quote, book, market, taker=False, **args)
    rest.take_why = take.reason
    return rest


def review(q: float, quote: Quote, side: str) -> tuple[str, float, float]:
    """A held position after the council's blind re-estimate (design section 8): (verdict, limit price, edge).

    HOLD while the market sits under our number, at it, or over it by less than SELL_GAP (João, 2026-12-08): the bet
    rides to the end (`plan` says whether to add while the edge clears the bar). The market SELL_GAP or more over our
    number: EXIT. Until 2026-12-08 a sale rested at our number once the edge fell under MIN_EDGE; in the history check
    (experiments/the_house/edge_gone.py) favourites like ours kept winning more often than their price after they rose.
    """
    q_s = q if side == "YES" else 1 - q
    bid, ask = quote.of(side)
    mid = (bid + ask) / 2
    edge = q_s - mid
    if edge > -C.SELL_GAP + EPS:
        return "HOLD", 0.0, edge
    if quote.spread <= C.MAX_SPREAD_TAKE + EPS:
        return "EXIT", bid, edge
    return "EXIT", on_tick(bid + quote.tick, quote.tick), edge
