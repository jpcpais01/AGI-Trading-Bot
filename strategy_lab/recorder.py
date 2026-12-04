"""Live recorder for the 5- and 15-minute crypto up/down markets (research only, places no orders).

What it keeps, so the last-seconds strategies can be tested on what was really in the book:
  book/<slug>.jsonl.gz   every CLOB market-channel message for that market from T-150 s to T+20 s,
                         each line {"r": local receive ms, "m": raw message}
  spot/<src>-<hour>.jsonl.gz   Binance BTCUSDT/ETHUSDT trades and Coinbase BTC-USD/ETH-USD ticker, same framing
  results.jsonl          per market after it ends: outcome, Chainlink priceToBeat and finalPrice, fee schedule

The exact settlement feed (Chainlink 60-second TWAP) now needs a Chainlink key on Polymarket's PolyBolt socket,
so spot prices are recorded as its proxy; priceToBeat/finalPrice from gamma calibrate the proxy afterwards.

Run:  python -m strategy_lab.recorder --out /home/user/data/live --assets btc,eth --hours 8
"""
import argparse
import gzip
import json
import os
import shutil
import threading
import time

import requests
import websocket

UA = {"User-Agent": "Mozilla/5.0 strategy-lab"}
GAMMA = "https://gamma-api.polymarket.com/events"
CLOB_WS = "wss://ws-subscriptions-clob.polymarket.com/ws/market"
TF = {"5m": 300, "15m": 900}
LEAD, TAIL = 150, 20  # seconds before / after the end that each book is recorded

stop = threading.Event()


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def gamma_event(slug, tries=6):
    for i in range(tries):
        try:
            r = requests.get(GAMMA, params={"slug": slug}, headers=UA, timeout=15)
            js = r.json()
            if js:
                return js[0]
        except Exception as e:  # network blips: retry
            log("gamma err", slug, repr(e)[:80])
        time.sleep(2 + 2 * i)
    return None


def record_book(slug, t_end, out):
    ev = gamma_event(slug)
    if not ev:
        log("no event", slug)
        return
    m = ev["markets"][0]
    toks = json.loads(m["clobTokenIds"])
    path = os.path.join(out, "book", slug + ".jsonl.gz")
    tmp = path + ".part"
    n = 0
    with gzip.open(tmp, "wt") as f:
        f.write(json.dumps({"r": int(time.time() * 1000), "meta": {"slug": slug, "t_end": t_end, "tokens": toks,
                                                                     "outcomes": m.get("outcomes"),
                                                                     "tick": m.get("orderPriceMinTickSize"),
                                                                     "fee": m.get("feeSchedule"),
                                                                     "eventMetadata": ev.get("eventMetadata")}}) + "\n")
        while time.time() < t_end + TAIL and not stop.is_set():
            try:
                ws = websocket.create_connection(CLOB_WS, timeout=5)
                ws.send(json.dumps({"assets_ids": toks, "type": "market"}))
                last_ping = time.time()
                while time.time() < t_end + TAIL and not stop.is_set():
                    if time.time() - last_ping > 9:
                        ws.send("PING")
                        last_ping = time.time()
                    try:
                        msg = ws.recv()
                    except websocket.WebSocketTimeoutException:
                        continue
                    if msg == "PONG":
                        continue
                    f.write('{"r":%d,"m":%s}\n' % (int(time.time() * 1000), msg.strip()))
                    n += 1
                ws.close()
            except Exception as e:
                log("book ws err", slug, repr(e)[:100])
                time.sleep(1)
    os.replace(tmp, path)
    log("book done", slug, n, "msgs")


def market_scheduler(assets, tfs, out):
    started = set()
    while not stop.is_set():
        now = time.time()
        for tf in tfs:
            d = TF[tf]
            # the market that ends next, and the one after it
            for k in (0, 1):
                t_end = (int(now) // d + 1 + k) * d
                if t_end - LEAD <= now < t_end:
                    for a in assets:
                        slug = f"{a}-updown-{tf}-{t_end - d}"
                        if slug not in started:
                            started.add(slug)
                            threading.Thread(target=record_book, args=(slug, t_end, out), daemon=True).start()
                            threading.Thread(target=fetch_result, args=(slug, t_end, out), daemon=True).start()
        time.sleep(0.5)


def fetch_result(slug, t_end, out):
    # wait for resolution, then store the outcome and the Chainlink strike/final
    time.sleep(max(0, t_end + 75 - time.time()))
    for i in range(12):
        ev = gamma_event(slug)
        if ev:
            m = ev["markets"][0]
            md = ev.get("eventMetadata") or {}
            if m.get("closed") and "finalPrice" in md:
                row = {"slug": slug, "t_end": t_end, "outcomePrices": m.get("outcomePrices"),
                       "priceToBeat": md.get("priceToBeat"), "finalPrice": md.get("finalPrice"),
                       "closedTime": m.get("closedTime"), "feeSchedule": m.get("feeSchedule"),
                       "volume": m.get("volume"), "cfg": m.get("cryptoMarketConfig")}
                with open(os.path.join(out, "results.jsonl"), "a") as f:
                    f.write(json.dumps(row) + "\n")
                return
        time.sleep(30)
    log("no result", slug)


def spot_stream(name, url, sub, out):
    while not stop.is_set():
        hour = None
        f = None
        fpath = None
        try:
            ws = websocket.create_connection(url, timeout=10)
            if sub:
                ws.send(json.dumps(sub))
            while not stop.is_set():
                h = time.strftime("%Y%m%d%H", time.gmtime())
                if h != hour:
                    if f:
                        f.close()
                        os.replace(fpath + ".part", fpath)
                    hour = h
                    fpath = os.path.join(out, "spot", f"{name}-{h}.jsonl.gz")
                    f = gzip.open(fpath + ".part", "at")
                msg = ws.recv()
                f.write('{"r":%d,"m":%s}\n' % (int(time.time() * 1000), msg.strip()))
        except Exception as e:
            log("spot err", name, repr(e)[:100])
            time.sleep(2)
        finally:
            if f:
                f.close()
                if os.path.exists(fpath + ".part"):
                    os.replace(fpath + ".part", fpath)


def syncer(out, dest, every=600):
    while not stop.is_set():
        time.sleep(every)
        try:
            for sub in ("book", "spot"):
                os.makedirs(os.path.join(dest, sub), exist_ok=True)
                for fn in os.listdir(os.path.join(out, sub)):
                    if fn.endswith(".part"):
                        continue
                    src, dst = os.path.join(out, sub, fn), os.path.join(dest, sub, fn)
                    if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
                        shutil.copyfile(src, dst)
            shutil.copyfile(os.path.join(out, "results.jsonl"), os.path.join(dest, "results.jsonl"))
            log("synced to", dest)
        except Exception as e:
            log("sync err", repr(e)[:120])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/home/user/data/live")
    ap.add_argument("--assets", default="btc,eth")
    ap.add_argument("--tfs", default="5m,15m")
    ap.add_argument("--hours", type=float, default=8)
    ap.add_argument("--sync", default="")
    a = ap.parse_args()
    for sub in ("book", "spot"):
        os.makedirs(os.path.join(a.out, sub), exist_ok=True)
    open(os.path.join(a.out, "results.jsonl"), "a").close()
    assets = a.assets.split(",")
    streams = [("binance", "wss://data-stream.binance.vision/stream?streams=" +
                "/".join(f"{x}usdt@trade" for x in assets), None),
               ("coinbase", "wss://ws-feed.exchange.coinbase.com",
                {"type": "subscribe", "product_ids": [f"{x.upper()}-USD" for x in assets], "channels": ["ticker"]})]
    for name, url, sub in streams:
        threading.Thread(target=spot_stream, args=(name, url, sub, a.out), daemon=True).start()
    if a.sync:
        threading.Thread(target=syncer, args=(a.out, a.sync), daemon=True).start()
    threading.Thread(target=market_scheduler, args=(assets, a.tfs.split(","), a.out), daemon=True).start()
    log("recording", assets, a.tfs, "for", a.hours, "h")
    time.sleep(a.hours * 3600)
    stop.set()
    time.sleep(TAIL + 5)
    log("stopped")


if __name__ == "__main__":
    main()
