"""Forecasts: the council's base and bear cases against QQQ, logged at each council and scored when they mature.

The council argues in expected excess return over QQQ (prompts/council.md, the FORECAST line):
    <Member>: FORECAST: <COIN> <horizon> base <±x>% p<0.xx> bear <±y>% p<0.xx> [bull <±z>% p<0.xx>] — <the path>
where each case is the name's return MINUS QQQ's over the horizon. `desk forecast add` stamps every line with the
name's and XYZ100's price (journal/forecasts.jsonl); `desk forecast score` sets each against what happened since, and
ranks the members by how close their expectations came, so the desk learns whose judgement to weigh (the Reviewer
reads it at every DEEP and BUILD council).
"""
from __future__ import annotations

import json
import re
import time

from . import core as K
from . import odds

LINE = re.compile(r"^\s*(?:[-*]\s*)?\**(?P<member>[A-Za-z][\w .'-]*?)\**\s*:\s*FORECAST:\s*(?P<coin>[A-Za-z0-9:]+)\s+"
                  r"(?P<hz>\d+(?:\.\d+)?\s*[dw])\s+(?P<rest>.*)$")
CASE = re.compile(r"\b(base|bear|bull)\s+([+-]?\d+(?:\.\d+)?)\s*%\s*,?\s*p\s*=?\s*(0?\.\d+|1(?:\.0+)?|0)\b", re.I)
# Members often type the sign as a Unicode minus (−) or a dash glued to the number ("bear –10%"): read it as "-".
SIGN = re.compile(r"[−‒–—﹣－](?=\d)")


def _file():
    return K.JOURNAL / "forecasts.jsonl"


def parse(text: str) -> list[dict]:
    """FORECAST lines -> [{member, coin, horizon, horizon_h, cases: {base: [x, p], ...}, exp, why}]. Lines whose
    probabilities do not add up to 1 (within 0.05) are skipped: a forecast must be a whole distribution."""
    out = []
    for raw in text.splitlines():
        raw = SIGN.sub("-", raw)
        m = LINE.match(raw)
        if not m:
            continue
        rest = m.group("rest")
        why = re.split(r"\s+[—–-]\s+", rest, maxsplit=1)
        cases = {k.lower(): [float(x), float(p)] for k, x, p in CASE.findall(why[0])}
        if "base" not in cases or "bear" not in cases or abs(sum(p for _, p in cases.values()) - 1) > 0.05:
            continue
        hz = m.group("hz").replace(" ", "")
        out.append({"member": m.group("member").strip(), "coin": K.coin(m.group("coin")), "horizon": hz,
                    "horizon_h": odds.parse_hours(hz), "cases": cases,
                    "exp": round(sum(x * p for x, p in cases.values()), 3),
                    "why": why[1].strip() if len(why) > 1 else ""})
    return out


def rows() -> list[dict]:
    f = _file()
    return [json.loads(x) for x in f.read_text().splitlines() if x.strip()] if f.exists() else []


def add(text: str, session: str = "") -> list[dict]:
    """Log the FORECAST lines in `text` with today's price of each name and of XYZ100."""
    got = parse(text)
    if not got:
        return []
    ms = K.markets()
    bench = float(ms[K.BENCH]["markPx"])
    now = int(time.time() * 1000)
    new = []
    for g in got:
        if g["coin"] not in ms:
            continue
        new.append(dict(g, t=K.now_iso(), ms=now, px0=float(ms[g["coin"]]["markPx"]), bench0=bench, session=session))
    with _file().open("a") as f:
        for r in new:
            f.write(json.dumps(r) + "\n")
    return new


def score(now_ms: int | None = None, marks: dict | None = None) -> dict:
    """Every logged forecast against what happened: the realised excess return vs QQQ so far (and at maturity), the
    error against its expectation, and, per member, the matured record (mean absolute error, how often the sign of
    the expectation was right)."""
    now_ms = now_ms or int(time.time() * 1000)
    if marks is None:
        ms = K.markets()
        marks = {c: float(m["markPx"]) for c, m in ms.items()}
    out, by = [], {}
    for r in rows():
        px, b = marks.get(r["coin"]), marks.get(K.BENCH)
        if not px or not b:
            continue
        xs = ((px / r["px0"] - 1) - (b / r["bench0"] - 1)) * 100
        frac = min(1.0, (now_ms - r["ms"]) / 3.6e6 / r["horizon_h"])
        matured = frac >= 1.0
        row = dict(r, realised=round(xs, 2), frac=round(frac, 3), matured=matured, err=round(xs - r["exp"], 2))
        out.append(row)
        if matured:
            m = by.setdefault(r["member"], {"n": 0, "abs_err": 0.0, "sign_ok": 0})
            m["n"] += 1
            m["abs_err"] += abs(xs - r["exp"])
            m["sign_ok"] += 1 if (xs >= 0) == (r["exp"] >= 0) else 0
    for m in by.values():
        m["mae"] = m["abs_err"] / m["n"]
        m["hit"] = m["sign_ok"] / m["n"]
    return {"rows": out, "members": by}


def report(res: dict) -> str:
    L = ["FORECASTS vs QQQ (excess return = the name's return minus XYZ100's, since the forecast)"]
    if not res["rows"]:
        return L[0] + "\n  none logged yet"
    mem = sorted(res["members"].items(), key=lambda kv: kv[1]["mae"])
    if mem:
        L.append("  members, matured forecasts (lower error = weigh more):")
        L += [f"    {k:<16} n {v['n']:>3}  mean abs error {v['mae']:5.1f} pts  sign right {v['hit'] * 100:3.0f}%"
              for k, v in mem]
    else:
        L.append("  no forecast has matured yet (the record starts at each one's horizon)")
    L.append("  open and matured, newest first:")
    for r in sorted(res["rows"], key=lambda r: -r["ms"])[:40]:
        cases = " ".join(f"{k} {x:+g}%@{p:g}" for k, (x, p) in r["cases"].items())
        state = "MATURED" if r["matured"] else f"{r['frac'] * 100:3.0f}% of {r['horizon']}"
        L.append(f"    {r['t'][:10]} {r['member']:<14} {r['coin'][4:]:<8} {cases:<40} E {r['exp']:+5.1f}%  "
                 f"so far {r['realised']:+6.1f}%  [{state}]")
    return "\n".join(L)
