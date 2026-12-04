"""Read the recorder's order books: best bid/ask and depth for both tokens at chosen seconds before the end."""
import glob
import gzip
import json
import os

import numpy as np
import pandas as pd

LIVE = "/home/user/data/live"


def replay(path, taus=(60, 30, 20, 10, 5, 3, 1)):
    """Yield one row per (tau, token): the book as it stood at T - tau (local receive time)."""
    with gzip.open(path, "rt") as f:
        raw = f.read()
    # the server's frames end with a newline, so early recordings split each record over two lines
    lines = raw.replace("\n}\n", "}\n").splitlines()
    meta = json.loads(lines[0])["meta"]
    t_end = meta["t_end"]
    toks = meta["tokens"]
    books = {t: {"bids": {}, "asks": {}} for t in toks}
    marks = sorted([(t_end - tau) * 1000 for tau in taus])
    out, k = [], 0
    trades = []

    def snap(at_ms):
        row = {"t_ms": at_ms}
        for i, t in enumerate(toks):
            b, a = books[t]["bids"], books[t]["asks"]
            bb = max((p for p, s in b.items() if s > 0), default=np.nan)
            ba = min((p for p, s in a.items() if s > 0), default=np.nan)
            row[f"bid{i}"], row[f"ask{i}"] = bb, ba
            row[f"bidsz{i}"] = b.get(bb, 0.0) if bb == bb else 0.0
            row[f"asksz{i}"] = a.get(ba, 0.0) if ba == ba else 0.0
            # cost to buy $10 and $100 of token i by walking the asks: average price paid
            for usd in (10, 100):
                left, sh, spent = usd, 0.0, 0.0
                for p in sorted(p for p, s in a.items() if s > 0):
                    take = min(a[p] * p, left)
                    sh += take / p
                    spent += take
                    left -= take
                    if left <= 1e-9:
                        break
                row[f"avgpx{i}_{usd}"] = spent / sh if left <= 1e-9 and sh > 0 else np.nan
        return row

    for line in lines[1:]:
        try:
            d = json.loads(line)
        except json.JSONDecodeError:  # an empty frame from the server ('"m":}'): nothing to apply
            continue
        r, m = d["r"], d["m"]
        while k < len(marks) and r >= marks[k]:
            out.append(snap(marks[k]))
            k += 1
        msgs = m if isinstance(m, list) else [m]
        for x in msgs:
            et = x.get("event_type")
            if et == "book":
                t = x["asset_id"]
                if t in books:
                    books[t]["bids"] = {float(l["price"]): float(l["size"]) for l in x.get("bids", [])}
                    books[t]["asks"] = {float(l["price"]): float(l["size"]) for l in x.get("asks", [])}
            elif "price_changes" in x:
                for c in x["price_changes"]:
                    t = c["asset_id"]
                    if t in books:
                        side = "bids" if c["side"] == "BUY" else "asks"
                        books[t][side][float(c["price"])] = float(c["size"])
            elif et == "last_trade_price":
                trades.append((r, x.get("asset_id"), float(x["price"]), float(x["size"]), x.get("side")))
    while k < len(marks):
        out.append(snap(marks[k]))
        k += 1
    df = pd.DataFrame(out)
    df["tau"] = [round(t_end - t / 1000) for t in df.t_ms]
    df["slug"] = meta["slug"]
    df["t_end"] = t_end
    return df, trades, meta


def all_books(pattern="*"):
    rows = []
    for p in sorted(glob.glob(os.path.join(LIVE, "book", pattern + ".jsonl.gz"))):
        try:
            df, _, _ = replay(p)
            rows.append(df)
        except Exception as e:
            print("skip", p, repr(e)[:80])
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def results():
    p = os.path.join(LIVE, "results.jsonl")
    rs = [json.loads(l) for l in open(p)] if os.path.exists(p) else []
    df = pd.DataFrame(rs)
    if len(df):
        df["up_won"] = df.outcomePrices.map(lambda s: 1 if json.loads(s)[0] == "1" else (0 if json.loads(s)[0] == "0" else np.nan))
    return df
