"""N4 live check: scan every active multi-outcome (negRisk) event's order books right now.
Sum of best YES bids > 1 means buying every NO pays more than it costs (payout n-1); sum of best YES asks < 1
means buying every YES does (payout 1). Costs: taker fee per leg (0.05 x p x (1-p), geopolitics 0), no slippage
beyond the top of book; the size available is the smallest top-of-book size across the legs."""
import json, sys, time
import requests
import pandas as pd

UA = {"User-Agent": "Mozilla/5.0 strategy-lab"}

def active_negrisk_events():
    evs, cur = [], None
    for _ in range(400):
        params = {"active": "true", "closed": "false", "limit": 100}
        if cur:
            params["after_cursor"] = cur
        js = requests.get("https://gamma-api.polymarket.com/events/keyset", headers=UA, timeout=30, params=params).json()
        evs += [e for e in js.get("events", []) if e.get("negRisk")]
        cur = js.get("next_cursor")
        if not cur or not js.get("events"):
            break
    return evs

def books(tokens):
    out = {}
    for i in range(0, len(tokens), 200):
        chunk = tokens[i:i + 200]
        for k in range(4):
            try:
                r = requests.post("https://clob.polymarket.com/books", headers=UA, timeout=30,
                                  json=[{"token_id": t} for t in chunk])
                for b in r.json():
                    out[b["asset_id"]] = b
                break
            except Exception as e:
                time.sleep(2 + k)
    return out

def best(levels, side):
    lv = [(float(l["price"]), float(l["size"])) for l in levels or []]
    if not lv:
        return None, 0.0
    p = max(lv)[0] if side == "bid" else min(lv)[0]
    return p, sum(s for q, s in lv if q == p)

def scan():
    evs = active_negrisk_events()
    rows, toks = [], []
    for e in evs:
        allm = e.get("markets", [])
        ms = [m for m in allm if not m.get("closed")]
        # closed outcomes must have resolved NO, so exactly one open outcome wins; every open one must be tradable
        def resolved_no(m):
            try:
                return json.loads(m.get("outcomePrices") or "[]")[0] in ("0", 0)
            except Exception:
                return False
        if len(ms) < 2 or not all(m.get("acceptingOrders") and m.get("enableOrderBook") for m in ms) or \
                not all(resolved_no(m) for m in allm if m.get("closed")):
            continue
        tags = {t.get("slug") for t in e.get("tags", []) or []}
        legs = []
        for m in ms:
            try:
                legs.append((m["id"], json.loads(m["clobTokenIds"])[0], m.get("question")))
            except Exception:
                pass
        rows.append((e["id"], e.get("title"), "geopolitics" in tags, legs))
        toks += [l[1] for l in legs]
    bk = books(toks)
    res = []
    for eid, title, geo, legs in rows:
        bids, asks, bsz, asz, ok = [], [], [], [], True
        for _, t, _ in legs:
            b = bk.get(t)
            if not b:
                ok = False
                break
            pb, sb = best(b.get("bids"), "bid")
            pa, sa = best(b.get("asks"), "ask")
            bids.append(pb); asks.append(pa); bsz.append(sb); asz.append(sa)
        if not ok:
            continue
        fr = 0.0 if geo else 0.05
        n = len(legs)
        row = dict(event_id=eid, title=title[:70], n=n)
        if all(x is not None for x in bids):
            # buy every NO at 1 - bid, payout n - 1
            cost = sum((1 - p) + fr * p * (1 - p) for p in bids)
            row.update(sum_bids=sum(bids), no_basket_edge=(n - 1) - cost, no_basket_size=min(bsz))
        if all(x is not None for x in asks):
            cost = sum(p + fr * p * (1 - p) for p in asks)
            row.update(sum_asks=sum(asks), yes_basket_edge=1 - cost, yes_basket_size=min(asz))
        res.append(row)
    df = pd.DataFrame(res)
    df["ts"] = int(time.time())
    return df

if __name__ == "__main__":
    df = scan()
    out = sys.argv[1] if len(sys.argv) > 1 else "/home/user/data/negrisk_scan.csv"
    df.to_csv(out, mode="a", header=not __import__("os").path.exists(out), index=False)
    pd.set_option("display.width", 250)
    print(len(df), "complete negRisk events with books")
    for c in ("no_basket_edge", "yes_basket_edge"):
        if c in df:
            print(c, "> 0:", (df[c] > 0).sum())
    cols = [c for c in ["event_id", "title", "n", "sum_bids", "no_basket_edge", "no_basket_size", "sum_asks", "yes_basket_edge", "yes_basket_size"] if c in df]
    print(df.sort_values("no_basket_edge", ascending=False)[cols].head(8).round(4).to_string())
    print(df.sort_values("yes_basket_edge", ascending=False)[cols].head(8).round(4).to_string())
