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
    out.push('TITLE='+await page.title());
    const srcs = await page.locator('script[src]').evaluateAll(xs=>xs.map(x=>x.getAttribute('src'))).catch(e=>['ERR '+e]);
    out.push('SCRIPTS='+JSON.stringify(srcs));
    const appSrc = srcs.find(s=>s && s.includes('/assets/'));
    if (appSrc) {
      const bundle = await page.evaluate(async (u) => { const r = await fetch(u); return await r.text(); }, appSrc);
      fs.writeFileSync('ce-bundle.js', bundle);
      out.push('BUNDLE_SAVED len='+bundle.length);
    }
  } catch(e) { out.push('ERROR '+e.stack); }
  fs.writeFileSync('ce-result.txt', out.join('\n\n'));
  await browser.close();
})();
