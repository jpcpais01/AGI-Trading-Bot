"""The chart: $100 through The House (B), the final-week version at full stakes and at the same risk, and the crowd
rule alone. Reads house.py's curves, writes chart_house.json, and fills chart_house.html into a PNG (Playwright).
Usage: python -I chart_house.py HOUSEDIR OUT.png"""
import json, subprocess, sys
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent
house, out = Path(sys.argv[1]), Path(sys.argv[2])
c = pd.read_parquet(house / "house_curves.parquet")
c["date"] = pd.to_datetime(c.day * 86400, unit="s").dt.strftime("%Y-%m-%d")
D = {s: [[r.date, round(float(r.equity), 1)] for r in g.itertuples()] for s, g in c.groupby("strategy")}
(HERE / "chart_house.json").write_text(json.dumps(D))
html = (HERE / "chart_house.html").read_text().replace("__DATA__", json.dumps(D))
tmp = out.with_suffix(".html")
tmp.write_text(html)
js = f"""const {{chromium}} = require('playwright');
(async () => {{ const b = await chromium.launch(); const p = await b.newPage({{viewport: {{width: 1080, height: 900}}, deviceScaleFactor: 2}});
await p.goto('file://{tmp}'); await p.waitForTimeout(300);
const el = await p.$('.card'); await el.screenshot({{path: '{out}'}}); await b.close(); }})();"""
subprocess.run(["node", "-e", js], check=True)
tmp.unlink()
print("wrote", out)
