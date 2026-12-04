"""Daily CLOB price snapshots (the price Polymarket charts, ~00:00 UTC each day) for the YES token of every market in
the universe. CLOB's /batch-prices-history takes 20 tokens a request.

    python -m experiments.fade_vs_ride.fetch_prices --tokens tokens.csv --out clob_daily.parquet

tokens.csv has columns market_id,token. Resumable: finished batches are appended to <out>.parts/.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import gzip
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

CLOB = "https://clob.polymarket.com"
HEAD = {"User-Agent": "research-backtest/0.1", "Content-Type": "application/json", "Accept-Encoding": "gzip"}


def post(path: str, payload: dict, tries: int = 8) -> dict:
    body = json.dumps(payload).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(CLOB + path, data=body, headers=HEAD, method="POST")
            with urllib.request.urlopen(req, timeout=90) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < tries - 1:
                time.sleep(min(60, 2 ** i))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if i < tries - 1:
                time.sleep(min(60, 2 ** i))
                continue
            raise
    raise RuntimeError("unreachable")


def fetch_batch(k: int, rows: list[tuple[str, str]], parts: Path) -> int:
    out = parts / f"{k:06d}.parquet"
    tok2mkt = {t: m for m, t in rows}
    d = post("/batch-prices-history", {"markets": list(tok2mkt), "interval": "max", "fidelity": 1440})
    recs = []
    for tok, pts in (d.get("history") or {}).items():
        m = tok2mkt.get(tok)
        for p in pts or []:
            recs.append((m, tok, int(p["t"]), float(p["p"])))
    pd.DataFrame(recs, columns=["market_id", "token", "t", "p"]).to_parquet(out, index=False)
    (parts / f"{k:06d}.json").write_text(json.dumps(list(tok2mkt)))   # the tokens asked, points or not
    return len(recs)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tokens", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    tk = pd.read_csv(a.tokens, dtype=str).dropna()
    parts = Path(a.out + ".parts")
    parts.mkdir(parents=True, exist_ok=True)
    done = set()
    for j in parts.glob("*.json"):
        if (parts / (j.stem + ".parquet")).exists():
            done.update(json.loads(j.read_text()))
    pairs = [(m, t) for m, t in zip(tk["market_id"], tk["token"]) if t not in done]
    start = max([int(j.stem) for j in parts.glob("*.json")] + [-1]) + 1
    batches = [pairs[i:i + 20] for i in range(0, len(pairs), 20)]
    print(f"{len(done)} tokens cached, {len(pairs)} to fetch in {len(batches)} batches", flush=True)
    t0, n_done, pts = time.time(), 0, 0
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(fetch_batch, start + k, b, parts) for k, b in enumerate(batches)]
        for f in cf.as_completed(futs):
            pts += max(f.result(), 0)
            n_done += 1
            if n_done % 100 == 0:
                print(f"{n_done}/{len(batches)} batches, {pts} points, {time.time() - t0:.0f}s", flush=True)
    want = set(tk["token"])
    df = pd.concat([pd.read_parquet(p) for p in sorted(parts.glob("*.parquet"))], ignore_index=True)
    df = df[df["token"].isin(want)].drop_duplicates(["token", "t"])
    df.to_parquet(a.out, index=False)
    print(f"done: {len(df)} points for {df['market_id'].nunique()} markets -> {a.out}", flush=True)


if __name__ == "__main__":
    main()
