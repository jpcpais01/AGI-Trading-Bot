"""results.json (+ the written copy) -> the one-file results page.

    python -m experiments.fade_vs_ride.page --results results.json --copy copy.json --out page.html

copy.json holds the words that depend on the result (title, lede, section headings and verdicts, method notes);
every number on the page is read from results.json by the page's script.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_COPY = {
    "TITLE": "Are Polymarket favourites priced too high, or too low?",
    "LEDE": "",
    "CALIB_H": "How often the favourite really won, against its price",
    "HEAT_H": "Where the gap is, and where it isn't",
    "HEAT_V": "",
    "TIME_H": "Time left is what matters",
    "TIME_V": "",
    "EQ_H": "Ride or fade, bet by bet",
    "TIMING_H": "Does the moment of entry matter?",
    "TIMING_V": "",
    "AREA_H": "By area, after costs",
    "ROB_H": "Does it survive the obvious checks?",
    "ROB_NOTE": "",
    "NOTES": [],
}


def render(results: dict, copy: dict) -> str:
    t = (HERE / "page_template.html").read_text()
    c = {**DEFAULT_COPY, **copy}
    for k, v in c.items():
        if k == "NOTES":
            v = "".join(f"<li>{n}</li>" for n in v)      # notes may carry simple inline markup we wrote ourselves
        elif k in ("LEDE", "HEAT_V", "TIME_V", "TIMING_V", "ROB_NOTE"):
            pass                                          # our own sentences, may carry <b>
        else:
            v = html.escape(v)
        t = t.replace(f"__{k}__", v)
    data = json.dumps(results, separators=(",", ":")).replace("</", "<\\/")
    return t.replace("__DATA__", data)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--copy")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = json.loads(Path(a.results).read_text())
    copy = json.loads(Path(a.copy).read_text()) if a.copy else {}
    Path(a.out).write_text(render(res, copy))
    print(f"-> {a.out} ({Path(a.out).stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
