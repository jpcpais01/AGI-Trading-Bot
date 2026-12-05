"""python -m world <fetch|panel|backtest|score|forecast|heads|markets|eras|page|infographic> [options]"""
from __future__ import annotations

import argparse
import time


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m world", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="download the raw data")
    f.add_argument("--refresh", action="store_true")
    sub.add_parser("panel", help="build the country-year panel")
    b = sub.add_parser("backtest", help="rolling-origin backtest of every model")
    b.add_argument("--first", type=int, default=1995, help="first origin year")
    b.add_argument("--last", type=int, default=2024, help="last origin year")
    b.add_argument("--models", default="all", help="comma list, e.g. persist,trend,ridge,gbm,latent,region")
    b.add_argument("--quick", action="store_true", help="every 3rd origin, small ensembles (a smoke run)")
    b.add_argument("--every", type=int, default=1, help="use every n-th origin (ablations)")
    b.add_argument("--part", action="store_true", help="save as <model>@<first>-<last>.npz (split a run over processes)")
    sub.add_parser("score", help="score the saved backtests: world/out/scorecard.json")
    fc = sub.add_parser("forecast", help="fit on all data and forecast")
    fc.add_argument("--refit", action="store_true", help="refit the final models (else reuse final_fit.pkl)")
    fc.add_argument("--fit-only", action="store_true", help="only fit and cache the final models")
    fc.add_argument("--model", default=None, help="blend, gbm or latent (default: the backtest's best)")
    sub.add_parser("heads", help="downstream heads on the latent state (Nasdaq)")
    mk = sub.add_parser("markets", help="invest in the countries the model rates best (no hindsight)")
    mk.add_argument("--refresh", action="store_true", help="download the stock returns again")
    sub.add_parser("eras", help="does a booming industry signal a new era of growth? (direct test)")
    sub.add_parser("page", help="build the world view page")
    sub.add_parser("infographic", help="one static image of the forecast: world/out/infographic.png")
    a = ap.parse_args(argv)
    t = time.time()
    if a.cmd == "fetch":
        from . import fetch
        fetch.run(refresh=a.refresh)
    elif a.cmd == "panel":
        from . import panel
        panel.build()
    elif a.cmd == "backtest":
        from . import backtest
        backtest.run(a.first, a.last, a.models, quick=a.quick, every=a.every, part=a.part)
    elif a.cmd == "score":
        from . import score
        score.run()
    elif a.cmd == "forecast":
        from . import forecast
        forecast.run(model=a.model, refit=a.refit, fit_only=a.fit_only)
    elif a.cmd == "heads":
        from . import heads
        heads.run()
    elif a.cmd == "markets":
        from . import markets
        markets.run(refresh=a.refresh)
    elif a.cmd == "eras":
        from . import eras
        eras.run()
    elif a.cmd == "page":
        from . import page
        page.build()
    elif a.cmd == "infographic":
        from . import infographic
        infographic.run()
    print(f"[{a.cmd}] done in {time.time() - t:.0f}s")


if __name__ == "__main__":
    main()
