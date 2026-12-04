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
from datetime import datetime, timezone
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
US, CROWD, TRACK = "#257de0", "#8a8a8a", "#cce3fd"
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


def _decision_names() -> dict:
    """Plain names from the decision tables (`| <name>, <id> ...`), newest block first: they cover every market a
    council saw, sold and passed ones included."""
    out: dict = {}
    if C.DECISIONS.exists():
        for line in C.DECISIONS.read_text().splitlines():
            m = re.match(r"\|\s*(.+?),\s*(\d{3,})\b", line)
            if m and m.group(2) not in out:
                out[m.group(2)] = m.group(1).strip()
    return out


def _short(question: str) -> str:
    q = re.sub(r"^Will\s+", "", (question or "").strip()).rstrip("?").strip()
    return q[:1].upper() + q[1:]


def _clv(tix: list[dict], marks: dict) -> dict:
    """Closing-line value of our buys, as `score` measures it: the side's latest mark minus what we paid."""
    trades = []
    for t in tix:
        if L.filled(t) <= 0 or t.get("action") != "BUY" or str(t["market"]) not in marks:
            continue
        later = [mid for ts, mid in marks[str(t["market"])] if ts > t["ts"]]
        if later:
            close = later[-1] if t["side"] == "YES" else 1 - later[-1]
            trades.append((float(t.get("fill_price") or t["price"]) + float(t.get("fee") or 0), close))
    return SC.clv(trades)


def build(state: dict, now: float | None = None) -> dict:
    """Everything the card shows, from the ledger alone (no network)."""
    now = time.time() if now is None else now
    mode = state.get("mode", "paper")
    start = float(state.get("start_cash") or C.START_CASH) if mode == "live" else C.START_CASH
    tix = [t for t in L.tickets() if (t.get("mode") or "paper") == mode]
    outs = L.outcomes()
    acct = L.account(tix, outs, start=start if mode == "live" else None, mode=mode)
    marks = L.marks()
    fc = L.forecasts()
    names = {**_decision_names(), **_names()}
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
        new = any(str(t["market"]) == market and t.get("action") == "BUY" and t.get("session") == session
                  for t in tix)
        positions.append({"market": market, "side": side, "shares": p["shares"], "cost": p["cost"], "value": value,
                          "pnl": value - p["cost"], "ours": ours, "crowd": mid, "new": new,
                          "name": names.get(market) or _short(p.get("question") or f.get("question") or market),
                          "ends": f.get("end")})
    positions.sort(key=lambda r: -r["value"])
    nav = acct["cash"] + invested

    moves = []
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
    held_markets = {p["market"] for p in positions}
    for f in fc:
        d = str(f.get("decision") or "")
        if f.get("session") == session and d.startswith("PASS") and str(f["market"]) not in held_markets:
            why = ("too close to the crowd" if "edge" in d or "gap" in d else "book too wide" if "spread" in d
                   else "cap reached" if "cap" in d else "passed")
            moves.append({"verb": "Passed", "name": names.get(str(f["market"])) or _short(f.get("question") or f["market"]),
                          "side": "",
                          "why": why})

    s = SC.summary(fc, outs)
    first = min((_epoch(t["ts"]) for t in tix), default=now)
    navs = [(first, start)] + [(_epoch(r["ts"]), float(r["nav"])) for r in L.rows(NAV) if r.get("mode", "paper") == mode]
    return {"mode": mode, "now": now, "session": session, "start": start, "nav": nav, "cash": acct["cash"],
            "invested": invested, "realized": acct["realized"],
            "open_pnl": sum(p["pnl"] for p in positions), "positions": positions, "moves": moves,
            "resolved": s["resolved"], "brier": {k: s[k]["brier"] for k in ("q_blend", "p_mid") if k in s},
            "clv": _clv(tix, marks), "day": max(1, int((now - first) // 86400) + 1), "navs": navs,
            "reserved": acct.get("reserved", 0.0)}


# ---- drawing ----

def _pct(x) -> str:
    return "–" if x is None else f"{x * 100:.0f}%"


def _delta(x: float, text: str) -> str:
    up = x >= 0.005
    down = x <= -0.005
    colour, arrow = (UP, "▲") if up else (DOWN, "▼") if down else (INK2, "●")
    return f'<span class="delta" style="color:{colour}">{arrow} {html.escape(text)}</span>'


def _dumbbell(ours, crowd) -> str:
    """Chance of Yes on a 0-100 track: the crowd's dot in gray, ours in blue, a bar between them."""
    if ours is None or crowd is None:
        return ""
    a, b = sorted((ours, crowd))
    return ('<div class="track"><div class="notch" style="left:0"></div><div class="notch" style="left:50%"></div>'
            '<div class="notch" style="left:100%"></div>'
            f'<div class="gap" style="left:{a * 100:.2f}%;width:{(b - a) * 100:.2f}%"></div>'
            f'<div class="dot crowd" style="left:{crowd * 100:.2f}%"></div>'
            f'<div class="dot us" style="left:{ours * 100:.2f}%"></div></div>')


def _sparkline(navs: list) -> str:
    pts = sorted(navs)
    if len(pts) < 3:
        return ""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1 = xs[0], xs[-1] if xs[-1] > xs[0] else xs[0] + 1
    lo, hi = min(ys + [pts[0][1]]), max(ys + [pts[0][1]])
    pad = (hi - lo) * 0.15 or 1.0
    lo, hi = lo - pad, hi + pad
    W, H = 456, 64
    sx = lambda x: (x - x0) / (x1 - x0) * W  # noqa: E731
    sy = lambda y: H - (y - lo) / (hi - lo) * H  # noqa: E731
    path = " ".join(f"{'M' if i == 0 else 'L'}{sx(x):.1f},{sy(y):.1f}" for i, (x, y) in enumerate(pts))
    base = sy(pts[0][1])
    return (f'<svg class="spark" viewBox="-6 -6 {W + 12} {H + 12}" width="100%" height="{H + 12}" role="img" '
            f'aria-label="NAV since the start"><line x1="0" x2="{W}" y1="{base:.1f}" y2="{base:.1f}" '
            f'stroke="{BASE}" stroke-width="1"/><path d="{path}" fill="none" stroke="{US}" stroke-width="2" '
            f'stroke-linejoin="round" stroke-linecap="round"/><circle cx="{sx(xs[-1]):.1f}" cy="{sy(ys[-1]):.1f}" '
            f'r="4" fill="{US}" stroke="#fff" stroke-width="2"/></svg>')


def _meter(value: float, total: float, cap: float | None = None) -> str:
    frac = max(0.0, min(1.0, value / total)) if total else 0.0
    mark = f'<div class="cap" style="left:{cap * 100:.1f}%"></div>' if cap is not None else ""
    return f'<div class="meter"><div class="fill" style="width:{frac * 100:.1f}%"></div>{mark}</div>'


def page(d: dict) -> str:
    when = datetime.fromtimestamp(d["now"], LOCAL).strftime("%a %-d %b %Y, %H:%M Lisbon")
    gain = d["nav"] - d["start"]
    rows = []
    for p in d["positions"]:
        tag = '<span class="tag">new today</span>' if p["new"] else ""
        ends = ""
        if p.get("ends"):
            ends = " · ends by " + datetime.fromtimestamp(_epoch(p["ends"]), timezone.utc).strftime("%b %-d")
        rows.append(
            f'<div class="pos"><div class="row"><div class="name">{html.escape(p["name"])}</div>'
            f'<div class="pnl">{_delta(p["pnl"], _money(p["pnl"], sign=True))}</div></div>'
            f'<div class="sub">We hold <b>{p["side"]}</b> {tag} · {p["shares"]:.2f} shares · '
            f'{_money(p["cost"])} → {_money(p["value"])}{ends}</div>'
            f'<div class="odds">Chance of Yes: <b class="k-us">us {_pct(p["ours"])}</b> · '
            f'<span class="k-crowd">crowd {_pct(p["crowd"])}</span></div>{_dumbbell(p["ours"], p["crowd"])}</div>')
    moves = []
    for m in d["moves"]:
        if m["verb"] == "Passed":
            right = html.escape(m["why"])
        elif m["verb"] == "Sold":
            right = "realized " + _delta(m["amount"], _money(m["amount"], sign=True))
        else:
            right = _money(m["amount"])
        side = f' <b>{m["side"]}</b>' if m["side"] else ""
        moves.append(f'<div class="move"><span class="verb v-{m["verb"].lower()}">{m["verb"]}</span>'
                     f'<span class="mname">{html.escape(m["name"])}{side}</span><span class="mr">{right}</span></div>')
    clv = d["clv"]
    clv_text = (f'{clv["mean"] * 100:+.1f} points a share over {clv["n"]} buys (t {clv["t"]:.1f})'
                if clv.get("n") else "no marks after our buys yet")
    if d["resolved"] and d["brier"]:
        brier = (f'Brier: ours {d["brier"].get("q_blend", float("nan")):.3f} vs the crowd '
                 f'{d["brier"].get("p_mid", float("nan")):.3f} (lower is better)')
    else:
        brier = "Brier score: from the first resolved market"
    deployed = d["invested"] / d["nav"] if d["nav"] else 0.0
    spark = _sparkline(d["navs"])
    css = f"""
    *{{box-sizing:border-box;margin:0;padding:0}}
    body{{background:#f9f9f9;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:{INK};
         width:520px;padding:16px}}
    .card{{background:#fff;border:1px solid rgba(11,11,11,.10);border-radius:14px;padding:18px 18px 14px;
          margin-bottom:12px}}
    h1{{font-size:19px;font-weight:650}} .when{{font-size:13px;color:{INK2};margin-top:2px}}
    .mode{{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.06em;color:{INK2};
          border:1px solid {BASE};border-radius:5px;padding:1px 6px;margin-left:6px;vertical-align:3px}}
    .label{{font-size:13px;color:{INK2}}} .hero{{font-size:46px;font-weight:650;line-height:1.1;margin-top:6px}}
    .delta{{font-weight:650;font-size:15px;white-space:nowrap}}
    .tiles{{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}}
    .tile{{border:1px solid {HAIR};border-radius:10px;padding:10px 12px}}
    .tile .v{{font-size:21px;font-weight:650;margin-top:2px}}
    .meter{{position:relative;height:8px;border-radius:4px;background:{TRACK};margin-top:8px;overflow:visible}}
    .meter .fill{{height:8px;border-radius:4px;background:{US}}}
    .meter .cap{{position:absolute;top:-3px;width:2px;height:14px;background:{INK2}}}
    .small{{font-size:12px;color:{INK2};margin-top:5px}}
    h2{{font-size:15px;font-weight:650;margin-bottom:8px}}
    .pos{{padding:11px 0;border-top:1px solid {HAIR}}} .pos:first-of-type{{border-top:none;padding-top:2px}}
    .row{{display:flex;justify-content:space-between;gap:12px;align-items:baseline}}
    .name{{font-size:15px;font-weight:600;line-height:1.3}}
    .sub,.odds{{font-size:13px;color:{INK2};margin-top:3px}} .sub b,.odds b{{color:{INK};font-weight:650}}
    .tag{{font-size:11px;font-weight:700;color:{US};border:1px solid {US};border-radius:5px;padding:0 5px;
         margin-left:2px}}
    .k-us::before,.k-crowd::before{{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;
         margin-right:5px;vertical-align:0}}
    .k-us::before{{background:{US}}} .k-crowd::before{{background:{CROWD}}}
    .track{{position:relative;height:16px;margin:8px 6px 0;border-top:1px solid transparent}}
    .track::before{{content:"";position:absolute;left:0;right:0;top:7px;height:2px;background:{HAIR}}}
    .gap{{position:absolute;top:6px;height:4px;background:{TRACK};border-radius:2px}}
    .dot{{position:absolute;top:2px;width:12px;height:12px;margin-left:-6px;border-radius:50%;
         box-shadow:0 0 0 2px #fff}}
    .dot.us{{background:{US}}} .dot.crowd{{background:{CROWD}}}
    .notch{{position:absolute;top:4px;width:1px;height:8px;margin-left:-0.5px;background:{BASE}}}
    .legend{{font-size:12px;color:{INK2};margin:-4px 0 6px}}
    .move{{display:flex;gap:10px;align-items:baseline;padding:7px 0;border-top:1px solid {HAIR};font-size:14px}}
    .move:first-of-type{{border-top:none}}
    .verb{{flex:0 0 62px;font-size:12px;font-weight:700;color:{INK2};text-transform:uppercase;letter-spacing:.04em}}
    .mname{{flex:1;line-height:1.3}} .mr{{white-space:nowrap;color:{INK2};font-size:13px}}
    .rec{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
    .foot{{font-size:11px;color:{INK2};line-height:1.4;padding:0 4px}}
    """
    tiles = (
        f'<div class="tile"><div class="label">Open P&amp;L</div><div class="v">'
        f'{_delta(d["open_pnl"], _money(d["open_pnl"], sign=True))}</div></div>'
        f'<div class="tile"><div class="label">Realized P&amp;L</div><div class="v">'
        f'{_delta(d["realized"], _money(d["realized"], sign=True))}</div></div>'
        f'<div class="tile"><div class="label">Cash</div><div class="v">{_money(d["cash"])}</div></div>'
        f'<div class="tile"><div class="label">In bets</div><div class="v">{_money(d["invested"])}</div>'
        f'{_meter(deployed, 1.0, C.CAP_DEPLOYED)}<div class="small">{deployed * 100:.0f}% of NAV · cap '
        f'{C.CAP_DEPLOYED * 100:.0f}%</div></div>')
    record = (
        f'<div class="tile"><div class="label">Resolved forecasts</div><div class="v">{d["resolved"]} '
        f'<span class="label">of {TRIAL_RESOLVED}</span></div>{_meter(d["resolved"], TRIAL_RESOLVED)}</div>'
        f'<div class="tile"><div class="label">Trial day</div><div class="v">{min(d["day"], TRIAL_DAYS)} '
        f'<span class="label">of {TRIAL_DAYS}</span></div>{_meter(d["day"], TRIAL_DAYS)}</div>')
    n_pos = len(d["positions"])
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>
<div class="card"><h1>Polymarket council<span class="mode">{d["mode"].upper()}</span></h1>
<div class="when">{html.escape(when)}</div>
<div class="label" style="margin-top:14px">Account value (NAV)</div>
<div class="hero">{_money(d["nav"])}</div>
<div style="margin-top:4px">{_delta(gain, f'{_money(gain, sign=True)} ({gain / d["start"] * 100:+.1f}%) since the {_money(d["start"])} start')}</div>
{spark}
<div class="tiles">{tiles}</div></div>
<div class="card"><h2>Open positions ({n_pos})</h2>
<div class="legend">Each line is the chance of Yes from 0% to 100%: <span class="k-us">us</span> vs
<span class="k-crowd">the crowd</span>. The wider the gap, the bigger our disagreement.</div>
{"".join(rows) or '<div class="small">None.</div>'}</div>
{f'<div class="card"><h2>Today&#39;s moves</h2>{"".join(moves)}</div>' if moves else ""}
<div class="card"><h2>Track record</h2><div class="rec">{record}</div>
<div class="small" style="margin-top:10px">Closing-line value: {html.escape(clv_text)}</div>
<div class="small">{html.escape(brier)}</div></div>
<div class="foot">Us: the council's number after its research. Crowd: Polymarket's midpoint at the last mark.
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

