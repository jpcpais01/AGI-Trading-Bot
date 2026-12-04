"""World-state forecaster: a model of how countries, regions and the world move over 1, 3 and 6 years.

Pipeline (python -m world <step>):
  fetch     download the raw yearly panels (World Bank, UNDP, OWID, IMF, PIP, mood indices, GDELT news)
  panel     build the country-year panel (transformed indicators) and the world-level mood series
  backtest  rolling-origin backtest: every model trained only on what was published before each origin
  score     skill vs "nothing changes" for countries, regions, the world, the IMF; the news/mood ablation
  forecast  fit on everything, forecast 2026/2027/2029/2032, roll up to 17 regions and the world
  heads     downstream questions answered from the world model (demo: the Nasdaq at 1, 3 and 6 years)
  page      write the JSON + HTML world view

Nothing here touches the trading desks (desk/, poly/, journal/).
"""
