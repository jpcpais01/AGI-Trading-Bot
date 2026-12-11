"""The stats card: one image João reads in ten seconds after every council (João, 2026-12-04: "send a diagram like
stats of our bets, pnl, open positions etc, in a clean simple way to see and understand immediately").

`python -m poly card` (phase 2 only: it shows prices) marks the held markets, then draws NAV, P&L, every open
position (our number vs the crowd's), today's moves and the track record into a PNG under the project files, and
appends the NAV to `ledger/nav.jsonl` so later cards can draw its line. Images never go into git.
"""
from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import config as C
from . import ledger as L
from . import score as SC

NAV = C.LEDGER / "nav.jsonl"
CARDS = Path(os.environ.get("POLY_CARDS", "/mnt/project-files/poly-cards"))
TRIAL_DAYS = 56            # the win condition: 8 weeks...
TRIAL_RESOLVED = 100       # ...and 100 resolved forecasts
LOCAL = ZoneInfo("Europe/Lisbon")

# The reference palette (light), from the dataviz method: blue is "us", gray is the crowd, status colours carry
# direction next to a sign and an arrow, never alone.
INK, INK2, HAIR, BASE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
US = "#257de0"
UP, DOWN = "#006c10", "#dc3c3d"


def _epoch(value) -> float:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return 0.0


def _money(x: float, sign: bool = False) -> str:
    s = f"${abs(x):,.2f}"
    if sign:
        return ("+" if x >= 0.005 else "−" if x <= -0.005 else "±") + s
    return ("−" if x < -0.005 else "") + s


def _names() -> dict:
    """Short names from the theses (`## <id> <name>: we hold <SIDE>`): the chair writes them for every held market."""
    out = {}
    path = C.NOTES / "theses.md"
    if path.exists():
        for line in path.read_text().splitlines():
            m = re.match(r"##\s+(\d+)\s+(.+?)(?::\s*we hold\s+\w+)?\s*$", line)
            if m:
                out[m.group(1)] = m.group(2).strip()
    return out


def _stories() -> dict:
    """Each market's `- Card: ...` line in the theses: the real-life situation and why we bet, in plain words."""
    out, current, card = {}, None, None
    path = C.NOTES / "theses.md"
    if path.exists():
        for line in path.read_text().splitlines():
            m = re.match(r"#{2,3}\s+(\d+)\s", line)
            if m:
                current, card = m.group(1), None
            elif current and line.strip().startswith("- Card:"):
                out[current] = line.strip()[len("- Card:"):].strip()
                card = current
            elif card and line.startswith("  ") and line.strip() and not line.strip().startswith("- "):
                out[card] += " " + line.strip()   # the file wraps at ~118 characters: the story goes on (Dec 5: cut)
            else:
                card = None
    return out


def _decision_names() -> dict:
    """Plain names from the decision tables (`| <name>, <id> ...`), newest block first: they cover every market a
    council saw, sold and passed ones included."""
    out: dict = {}
    if C.DECISIONS.exists():
        for line in C.DECISIONS.read_text().splitlines():
            # the id closes the first cell: a name may hold commas of its own ("exchange of 1,000+ by Dec 15, 7373957")
            m = re.match(r"\|\s*([^|]+?),\s*(\d{3,})\s*\|", line)
            if m and m.group(2) not in out:
                out[m.group(2)] = m.group(1).strip()
    return out


def _short(question: str) -> str:
    q = re.sub(r"^Will\s+", "", (question or "").strip()).rstrip("?").strip()
    return q[:1].upper() + q[1:]


def _clv(tix: list[dict], marks: dict) -> dict:
    """Closing-line value of our buys, as `score` measures it: the side's latest mark minus what we paid. Split in two
    where the ticket kept the crowd's mid at the order (`mid`, on our side): how far the crowd has moved since
    (`move`) and what buying at once cost over that mid (`paid`: the half-spread and the fee). Dec 8: on the day of
    the buys the card said the crowd had "moved against us by 0.7 points a bet" when no price had moved at all: the
    0.7 was the spread we paid to fill at once."""
    trades, moved, paid = [], [], []
    for t in tix:
        if L.filled(t) <= 0 or t.get("action") != "BUY" or str(t["market"]) not in marks:
            continue
        later = [mid for ts, mid in marks[str(t["market"])] if ts > t["ts"]]
        if later:
            close = later[-1] if t["side"] == "YES" else 1 - later[-1]
            basis = float(t.get("fill_price") or t["price"]) + float(t.get("fee") or 0)
            trades.append((basis, close))
            if t.get("mid") is not None:
                moved.append(close - float(t["mid"]))
                paid.append(basis - float(t["mid"]))
    out = SC.clv(trades)
    if out.get("n") and moved and len(moved) == out["n"]:
        out["move"], out["paid"] = sum(moved) / len(moved), sum(paid) / len(paid)
    return out


def _moved_line(clv: dict) -> str:
    """The scorecard's line on the crowd since our buys, the spread we paid kept apart from the crowd's move."""
    if not clv.get("n"):
        return ""
    n = f'({clv["n"]} buys)'
    if "move" not in clv:
        return (f'Since we bought, the crowd moved {"our way" if clv["mean"] >= 0 else "against us"} by '
                f'{abs(clv["mean"]) * 100:.1f} points a bet on average {n}.')
    move, paid = clv["move"] * 100, clv["paid"] * 100
    crowd = ("the crowd has not moved" if abs(move) < 0.05 else
             f'the crowd moved {"our way" if move > 0 else "against us"} by {abs(move):.1f} points a bet')
    cost = (f'; buying at once cost {paid:.1f} points a bet over its price (the spread and fee)' if paid >= 0.05
            else "")
    return f"Since we bought, {crowd}{cost} {n}."


def build(state: dict, now: float | None = None) -> dict:
    """Everything the card shows, from the ledger alone (no network)."""
    now = time.time() if now is None else now
    mode = state.get("mode", "paper")
    start = L.live_start(state) if mode == "live" else C.START_CASH
    tix = [t for t in L.tickets() if (t.get("mode") or "paper") == mode]
    outs = L.outcomes()
    acct = L.account(tix, outs, start=start if mode == "live" else None, mode=mode)
    marks = L.marks()
    fc = L.forecasts()
    names = {**_decision_names(), **_names()}
    stories = _stories()
    latest_fc: dict = {}
    for f in fc:                                    # the latest session's row per market
        latest_fc[str(f["market"])] = f
    sessions = sorted({str(t.get("session")) for t in tix if t.get("session")} |
                      {str(f.get("session")) for f in fc if f.get("session")})
    session = sessions[-1] if sessions else ""

    positions, invested = [], 0.0
    for (market, side), p in acct["positions"].items():
        f = latest_fc.get(market, {})
        mid = marks.get(market, [(None, None)])[-1][1]
        value = p["shares"] * (mid if side == "YES" else 1 - mid) if mid is not None else p["cost"]
        invested += value
        ours = f.get("q_informed", f.get("q_blind"))
        buys = [t for t in tix if str(t["market"]) == market and t.get("side") == side and t.get("action") == "BUY"
                and L.filled(t) > 0]
        n = sum(L.filled(t) for t in buys)
        at_buy = (sum(L.filled(t) * float(t.get("mid") or t.get("fill_price") or t["price"]) for t in buys) / n
                  if n else None)
        flip = (lambda x: x) if side == "YES" else (lambda x: None if x is None else 1 - x)
        new = any(t.get("session") == session for t in buys)
        first = min((str(t.get("session") or "") for t in buys), default="")   # the council that bought it
        fb = next((x for x in fc if str(x["market"]) == market and str(x.get("session") or "") == first), {})
        ours_buy = fb.get("q_informed_first", fb.get("q_informed", fb.get("q_blind")))  # the number it was sized on
        positions.append({"market": market, "side": side, "shares": p["shares"], "cost": p["cost"], "value": value,
                          "pnl": value - p["cost"], "ours": flip(ours), "ours_buy": flip(ours_buy),
                          "crowd": flip(mid), "crowd_buy": at_buy,
                          "new": new, "story": stories.get(market, ""),
                          "name": names.get(market) or _short(p.get("question") or f.get("question") or market),
                          "ends": f.get("end")})
    positions.sort(key=lambda r: -r["value"])
    nav = acct["cash"] + invested

    moves = []
    # Bets a resolution closed since the previous council's card, the biggest news first. Dec 10: the Mamdani No
    # settled won mid-council and simply left the open bets; the card had no line to say where it went.
    since = max((_epoch(r["ts"]) for r in L.rows(NAV) if r.get("mode", "paper") == mode
                 and str(r.get("session") or "") != session), default=0.0)
    settled_at = {str(r["market"]): _epoch(r.get("ts")) for r in L.rows(C.OUTCOMES) if r.get("outcome") is not None}
    settled = acct.get("settled", [])
    for s in sorted(settled, key=lambda s: -abs(s["pnl"])):
        if settled_at.get(str(s["market"]), 0.0) > since:
            moves.append({"verb": "Won" if s["pnl"] > 0 else "Lost", "side": s["side"], "amount": s["pnl"],
                          "name": names.get(str(s["market"])) or _short(s.get("question") or s["market"])})
    for t in tix:
        if t.get("session") != session or L.filled(t) <= 0:
            continue
        m = str(t["market"])
        name = names.get(m) or _short(t.get("question") or m)
        if t.get("action") == "BUY":
            moves.append({"verb": "Bought", "name": name, "side": t["side"],
                          "amount": L.filled(t) * (float(t.get("fill_price") or t["price"]) + float(t.get("fee") or 0))})
        else:
            before = L.account([x for x in tix if x is not t], outs, start=start if mode == "live" else None,
                               mode=mode)
            moves.append({"verb": "Sold", "name": name, "side": t["side"],
                          "amount": acct["realized"] - before["realized"]})
    for t in tix:              # live orders this council left resting: money set aside, or a held bet offered for sale
        left = L.resting(t, now)
        if t.get("session") != session or left <= 0:
            continue
        until = str(t.get("expires") or "")
        until = f" until {until[11:16]} UTC" if len(until) >= 16 else ""
        name = names.get(str(t["market"])) or _short(t.get("question") or t["market"])
        if t.get("action") == "BUY":
            moves.append({"verb": "Bid", "name": name, "side": t["side"], "amount": left * float(t["price"]),
                          "why": f"{_money(left * float(t['price']))} resting{until}"})
        else:    # Dec 7: two review SELLs rested at our number and the card showed neither
            moves.append({"verb": "Selling", "name": name, "side": t["side"], "amount": left * float(t["price"]),
                          "why": f"{left:g} sh at {float(t['price']) * 100:g}¢{until}"})
    held_markets = {p["market"] for p in positions}
    # Each held bet this council re-checked and kept. Dec 8: João asked whether the council reviews every open bet;
    # the card showed a review only where our number moved (Huang pardon 98.5% → 98.8%), and the measles bet,
    # re-checked to the same 94%, showed nothing.
    for p in positions:
        if latest_fc.get(p["market"], {}).get("session") != session or not str(
                latest_fc[p["market"]].get("decision") or "").startswith("HOLD"):
            continue
        before = [x for x in fc if str(x["market"]) == p["market"] and str(x.get("session") or "") < session
                  and x.get("q_informed", x.get("q_blind")) is not None]
        prior = max(before, key=lambda x: str(x.get("session") or ""), default=None)
        was = None if prior is None else float(prior.get("q_informed", prior.get("q_blind")))
        was = None if was is None else was if p["side"] == "YES" else 1 - was
        moves.append({"verb": "Reviewed", "name": p["name"], "side": p["side"],
                      "why": (f"kept · ours {_pct(was)} → {_pct(p['ours'])}" if was is not None
                              and _pct(was) != _pct(p["ours"]) else f"kept · ours still {_pct(p['ours'])}")})
    for f in fc:
        d = str(f.get("decision") or "")
        if f.get("session") == session and d.startswith("PASS") and str(f["market"]) not in held_markets:
            why = ("the chair passed" if d.startswith("PASS (chair)") else
                   "priced outside 75-95¢" if "c band" in d else "due too far out" if "-day limit" in d else
                   "under the 75% floor" if "floor" in d else
                   "too close to the crowd" if "edge" in d or "gap" in d else "book too wide" if "spread" in d
                   else "cap reached" if "cap" in d else "passed")
            moves.append({"verb": "Passed", "name": names.get(str(f["market"])) or _short(f.get("question") or f["market"]),
                          "side": "",
                          "why": why})

    s = SC.summary(fc, outs)
    first = min((_epoch(t["ts"]) for t in tix), default=now)
    # The NAV line: the start, then each Lisbon day's last NAV (today's is this card's). Cards drawn hours apart
    # inside one day would otherwise draw the marks' intraday wobble as a cliff at the right edge.
    daily = {}
    for ts, v in sorted([(_epoch(r["ts"]), float(r["nav"])) for r in L.rows(NAV) if r.get("mode", "paper") == mode]
                        + [(now, nav)]):
        daily[datetime.fromtimestamp(ts, LOCAL).date()] = (ts, v)
    navs = [(first, start)] + [daily[k] for k in sorted(daily) if daily[k][0] >= first]
    return {"mode": mode, "now": now, "session": session, "start": start, "nav": nav, "cash": acct["cash"],
            "invested": invested, "realized": acct["realized"],
            "open_pnl": sum(p["pnl"] for p in positions), "positions": positions, "moves": moves,
            "resolved": s["resolved"], "forecasts": len(fc), "brier": s.get("ours_vs_crowd") or {},
            "clv": _clv(tix, marks), "day": max(1, int((now - first) // 86400) + 1), "navs": navs,
            "reserved": acct.get("reserved", 0.0),
            "record": {"won": sum(1 for x in settled if x["pnl"] > 0), "lost": sum(1 for x in settled if x["pnl"] <= 0),
                       "settled_pnl": sum(x["pnl"] for x in settled),
                       "sold": len({str(t["market"]) for t in tix if t.get("action") == "SELL" and L.filled(t) > 0}),
                       "sold_pnl": acct["realized"] - sum(x["pnl"] for x in settled)}}


def _record_line(r: dict) -> str:
    """The bets' own record: how many settled won or lost and what they made, and what the early sales made."""
    if not r or not (r["won"] or r["lost"] or r["sold"]):
        return "No bet has settled yet."
    line = (f'Bets settled: {r["won"]} won, {r["lost"]} lost ({_money(r["settled_pnl"], sign=True)}).'
            if r["won"] or r["lost"] else "No bet has settled yet.")
    if r["sold"]:
        line += f' Sold before the end: {r["sold"]} ({_money(r["sold_pnl"], sign=True)}).'
    return line


# ---- drawing ----

def _pct(x) -> str:
    if x is None:
        return "–"
    if 0 < x < 0.0005 or 0.9995 <= x < 1:  # never round a live chance to a certainty
        return "<0.1%" if x < 0.5 else ">99.9%"
    if x < 0.095 or x > 0.905:  # a tenth of a point matters near the ends (7.5% -> 6%), but never a bare ".0"
        s = f"{x * 100:.1f}"
        return (s[:-2] if s.endswith(".0") else s) + "%"
    return f"{x * 100:.0f}%"


def _ours(p: dict) -> str:
    """Our number, and the one the bet was sized on when a later council (or a correction) changed it."""
    now, then = _pct(p["ours"]), _pct(p.get("ours_buy"))
    return f"<b>{now}</b>" if then in (now, "–") else f"<b>{then}</b> → <b>{now}</b>"


def _delta(x: float, text: str) -> str:
    up = x >= 0.005
    down = x <= -0.005
    colour, arrow = (UP, "▲") if up else (DOWN, "▼") if down else (INK2, "●")
    return f'<span class="delta" style="color:{colour}">{arrow} {html.escape(text)}</span>'


def _sparkline(navs: list) -> str:
    pts = sorted(navs)
    if len(pts) < 3:  # the start and one day: nothing to draw yet
        return ""
    since = datetime.fromtimestamp(pts[0][0], LOCAL).strftime("%b %-d")
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1 = xs[0], xs[-1] if xs[-1] > xs[0] else xs[0] + 1
    lo, hi = min(ys), max(ys)
    pad = (hi - lo) * 0.15 or 1.0
    lo, hi = lo - pad, hi + pad
    W, H = 456, 56
    sx = lambda x: (x - x0) / (x1 - x0) * W  # noqa: E731
    sy = lambda y: H - (y - lo) / (hi - lo) * H  # noqa: E731
    path = " ".join(f"{'M' if i == 0 else 'L'}{sx(x):.1f},{sy(y):.1f}" for i, (x, y) in enumerate(pts))
    base = sy(pts[0][1])
    return (f'<svg class="spark" viewBox="-6 -6 {W + 12} {H + 12}" width="100%" height="{H + 12}" role="img" '
            f'aria-label="NAV since the start"><line x1="0" x2="{W}" y1="{base:.1f}" y2="{base:.1f}" '
            f'stroke="{BASE}" stroke-width="1"/><path d="{path}" fill="none" stroke="{US}" stroke-width="2" '
            f'stroke-linejoin="round" stroke-linecap="round"/><circle cx="{sx(xs[-1]):.1f}" cy="{sy(ys[-1]):.1f}" '
            f'r="4" fill="{US}" stroke="#fff" stroke-width="2"/></svg>'
            f'<div class="hint">NAV at the end of each day since {since} (gray: the start)</div>')


def page(d: dict) -> str:
    when = datetime.fromtimestamp(d["now"], LOCAL).strftime("%a %-d %b %Y, %H:%M Lisbon")
    gain = d["nav"] - d["start"]
    bets = []
    for p in d["positions"]:
        new = '<span class="new">NEW</span>' if p["new"] else ""
        story = f'<div class="story">{html.escape(p["story"])}</div>' if p.get("story") else ""
        bets.append(
            f'<div class="bet"><div class="row"><div class="name"><span class="side s-{p["side"].lower()}">'
            f'{p["side"]}</span>{html.escape(p["name"])}{new}</div>'
            f'<div class="pnl">{_delta(p["pnl"], _money(p["pnl"], sign=True))}</div></div>'
            f'<div class="nums"><span>Crowd <b>{_pct(p["crowd_buy"])}</b> at buy → <b>{_pct(p["crowd"])}</b> now</span>'
            f'<span class="us">Us {_ours(p)}</span><span class="in">{_money(p["cost"])} in</span></div>'
            f'{story}</div>')
    moves = []
    for m in d["moves"]:
        if m["verb"] in ("Passed", "Bid", "Selling", "Reviewed"):
            right = html.escape(m["why"])
        elif m["verb"] in ("Sold", "Won", "Lost"):
            right = _delta(m["amount"], _money(m["amount"], sign=True))
        else:
            right = _money(m["amount"])
        side = f' <span class="side s-{m["side"].lower()}">{m["side"]}</span>' if m["side"] else ""
        moves.append(f'<div class="move"><span class="verb">{m["verb"]}</span>'
                     f'<span class="mname">{html.escape(m["name"])}{side}</span><span class="mr">{right}</span></div>')
    moved = _moved_line(d["clv"])
    # João, Dec 11, asked what "forecasts resolved" meant and why there were 246 of them: the line grades the blind
    # first pass (every market a council forecast, bet on or not), not the bets, and says so.
    screen = "Blind first pass (every market the council forecast, bets or not)"
    if d["resolved"] and d["brier"]:
        judged = (f'{screen}: {d["resolved"]} of {d.get("forecasts") or d["resolved"]} settled · Brier score, ours '
                  f'{d["brier"]["ours"]:.3f} vs the crowd\'s {d["brier"]["crowd"]:.3f} (0 is perfect, 0.25 is always '
                  f'saying 50%) · day {d["day"]} of {TRIAL_DAYS}')
    else:
        judged = (f'{screen}: too early to judge, {d["resolved"]} of {TRIAL_RESOLVED} settled, day '
                  f'{min(d["day"], TRIAL_DAYS)} of {TRIAL_DAYS}.')
    css = f"""
    *{{box-sizing:border-box;margin:0;padding:0}}
    body{{background:#f9f9f9;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:{INK};
         width:520px;padding:16px}}
    .card{{background:#fff;border:1px solid rgba(11,11,11,.10);border-radius:14px;padding:18px;margin-bottom:12px}}
    h1{{font-size:18px;font-weight:650}} .when{{font-size:13px;color:{INK2};margin-top:2px}}
    .mode{{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;color:{INK2};
          border:1px solid {BASE};border-radius:5px;padding:1px 6px;margin-left:6px;vertical-align:2px}}
    .hero{{font-size:48px;font-weight:650;line-height:1.05;margin-top:14px}}
    .delta{{font-weight:650;white-space:nowrap}}
    .heroline{{font-size:15px;margin-top:6px}}
    .tiles{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-top:16px}}
    .tile{{border:1px solid {HAIR};border-radius:10px;padding:9px 11px}}
    .tile .l{{font-size:12px;color:{INK2}}} .tile .v{{font-size:19px;font-weight:650;margin-top:1px}}
    h2{{font-size:16px;font-weight:650}} .hint{{font-size:12px;color:{INK2};margin:3px 0 4px}}
    .bet{{padding:12px 0;border-top:1px solid {HAIR}}} .bet:first-of-type{{border-top:none}}
    .row{{display:flex;justify-content:space-between;gap:12px;align-items:baseline}}
    .name{{font-size:15px;font-weight:600;line-height:1.3}} .pnl{{font-size:15px}}
    .side{{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.04em;border-radius:5px;
          padding:1px 6px;margin-right:7px;vertical-align:1px;color:#fff}}
    .s-yes{{background:{US}}} .s-no{{background:#6a4ce2}}
    .new{{display:inline-block;font-size:10px;font-weight:700;letter-spacing:.05em;color:{US};
         border:1px solid {US};border-radius:5px;padding:0 5px;margin-left:7px;vertical-align:2px}}
    .nums{{display:flex;flex-wrap:wrap;gap:2px 16px;font-size:14px;color:{INK2};margin-top:6px}}
    .nums span{{white-space:nowrap}}
    .nums b{{color:{INK};font-weight:650}} .nums .us b{{color:{US}}} .nums .in{{margin-left:auto}}
    .story{{font-size:13px;color:{INK2};line-height:1.4;margin-top:6px}}
    .move{{display:flex;gap:10px;align-items:baseline;padding:7px 0;border-top:1px solid {HAIR};font-size:14px}}
    .move:first-of-type{{border-top:none}}
    .verb{{flex:0 0 76px;font-size:12px;font-weight:700;color:{INK2};text-transform:uppercase;letter-spacing:.04em}}
    .mname{{flex:1;line-height:1.3}} .mname .side{{margin:0 0 0 6px}} .mr{{white-space:nowrap;color:{INK2};font-size:13px}}
    .line{{font-size:14px;line-height:1.45;margin-top:4px}}
    .foot{{font-size:11px;color:{INK2};line-height:1.45;padding:0 4px}}
    """
    tiles = (f'<div class="tile"><div class="l">Cash</div><div class="v">{_money(d["cash"])}</div></div>'
             f'<div class="tile"><div class="l">In bets</div><div class="v">{_money(d["invested"])}</div></div>'
             f'<div class="tile"><div class="l">Open bets</div><div class="v">{len(d["positions"])}</div></div>')
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>
<div class="card"><h1>Polymarket council<span class="mode">{d["mode"].upper()}</span></h1>
<div class="when">{html.escape(when)}</div>
<div class="hero">{_money(d["nav"])}</div>
<div class="heroline">{_delta(gain, f'{_money(gain, sign=True)} ({gain / d["start"] * 100:+.1f}%)')} since the {_money(d["start"])} start</div>
{_sparkline(d["navs"])}
<div class="tiles">{tiles}</div></div>
<div class="card"><h2>Open bets</h2>
<div class="hint">The chance each bet wins, when we bought → now: the crowd's, and ours.</div>
{"".join(bets) or '<div class="story">None.</div>'}</div>
{f'<div class="card"><h2>Today</h2>{"".join(moves)}</div>' if moves else ""}
<div class="card"><h2>Scorecard</h2><div class="line">{html.escape(_record_line(d.get("record") or {}))}</div>
<div class="line">{html.escape(judged)}</div>
{f'<div class="line">{html.escape(moved)}</div>' if moved else ""}</div>
<div class="foot">Crowd: Polymarket's price, the chance it gives our side (a share pays $1 if it wins). Us: the
council's own number, which changes only when a council re-checks the bet: when its price moves
{C.REVIEW_MOVE * 100:.0f} points, a date in its story comes near, or {C.REVIEW_EVERY_DAYS:g} days pass.
{"Paper money until the executor on João's computer goes live." if d["mode"] == "paper" else "Live money."}</div>
</body></html>"""


_RENDER_JS = r"""
const { chromium } = require('playwright');
(async () => {
  const [src, out] = process.argv.slice(1);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 552, height: 800 }, deviceScaleFactor: 3 });
  await p.goto('file://' + src);
  await p.screenshot({ path: out, fullPage: true });
  await b.close();
})().catch(e => { console.error(e.message); process.exit(1); });
"""


def render(src: Path, out: Path) -> bool:
    """HTML to PNG with the pre-installed headless Chromium. False when there is no browser."""
    node = shutil.which("node")
    if not node:
        return False
    try:
        r = subprocess.run([node, "-e", _RENDER_JS, str(src.resolve()), str(out.resolve())],
                           capture_output=True, text=True, timeout=90)
        return r.returncode == 0 and out.exists()
    except (OSError, subprocess.SubprocessError):
        return False


def make(state: dict, out_dir: Path | None = None, record: bool = True, now: float | None = None) -> dict:
    """Build, draw and render the card; append the NAV row. Returns the data and the files written."""
    d = build(state, now)
    out_dir = Path(out_dir or CARDS)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M", time.gmtime(d["now"]))
    src = out_dir / f"{stamp}.html"
    src.write_text(page(d))
    png = out_dir / f"{stamp}.png"
    ok = render(src, png)
    if record:
        L.append(NAV, {"nav": round(d["nav"], 4), "cash": round(d["cash"], 4), "invested": round(d["invested"], 4),
                       "realized": round(d["realized"], 4), "mode": d["mode"], "session": d["session"]})
    return {"data": d, "html": src, "png": png if ok else None}

