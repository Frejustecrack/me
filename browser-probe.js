const { chromium } = require('playwright-core');
const fs = require('fs');
(async () => {
  const browser = await chromium.launch({headless:true, args:['--disable-blink-features=AutomationControlled']});
  const context = await browser.newContext({
    userAgent: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
    viewport: {width: 1366, height: 768}
  });
  const page = await context.newPage();
  const requests=[];
  page.on('request', r => requests.push(`${r.method()} ${r.url()}`));
  const out=[];
  try {
    await page.goto('https://df9b5fc6-ec33-41dc-8252-72bf1021b152.redx.site/', {waitUntil:'domcontentloaded', timeout:60000});
    await page.waitForTimeout(25000);
    out.push('TITLE='+await page.title());
    out.push('URL='+page.url());
    out.push('BODY='+await page.locator('body').innerText().catch(e=>'ERR '+e));
    out.push('HTML='+await page.content());
    out.push('SCRIPTS='+await page.locator('script[src]').evaluateAll(xs=>xs.map(x=>x.src)).catch(e=>'ERR '+e));
    out.push('LINKS='+await page.locator('link[href]').evaluateAll(xs=>xs.map(x=>x.href)).catch(e=>'ERR '+e));
    out.push('REQUESTS='+requests.join('\n'));
    out.push('COOKIES='+JSON.stringify(await context.cookies()));
    const scripts = await page.locator('script:not([src])').evaluateAll(xs=>xs.map(x=>x.innerHTML)).catch(e=>['ERR '+e]);
    out.push('INLINE_SCRIPTS='+JSON.stringify(scripts));
    const bundle = await page.evaluate(async () => {
      const res = await fetch('/assets/index-Ddy5ecth.js');
      return await res.text();
    });
    out.push('BUNDLE='+bundle);
  } catch(e) { out.push('ERROR '+e.stack); }
  fs.writeFileSync('ctf-browser-result.txt', out.join('\n\n'));
  await browser.close();
})();
