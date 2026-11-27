const { chromium } = require('playwright-core');
const fs = require('fs');
(async () => {
  const browser = await chromium.launch({headless:true, args:['--disable-blink-features=AutomationControlled']});
  const context = await browser.newContext({
    userAgent: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    viewport: {width: 1366, height: 768}
  });
  const page = await context.newPage();
  const out=[];
  try {
    await page.goto('https://21ef652b-0b43-4745-8a89-757408533160.redx.site/', {waitUntil:'domcontentloaded', timeout:60000});
    await page.waitForTimeout(20000);
    const app = await page.evaluate(async () => { const r = await fetch('/js/app.js'); return await r.text(); });
    fs.writeFileSync('ce-bundle.js', app);
    out.push('APPJS len='+app.length);
  } catch(e) { out.push('ERROR '+e.stack); }
  fs.writeFileSync('ce-result.txt', out.join('\n'));
  await browser.close();
})();
