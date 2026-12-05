const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 800 }, deviceScaleFactor: 2 });
  await p.goto('file://' + process.argv[2]);
  const el = await p.$('.card');
  await el.screenshot({ path: process.argv[3] });
  await b.close();
})();
