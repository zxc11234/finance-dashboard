const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  for (const vp of [{w:1366,h:900,n:'desktop'},{w:390,h:844,n:'mobile'}]) {
    const p = await b.newPage({ viewport: { width: vp.w, height: vp.h } });
    const errs = [];
    p.on('console', m => { if (m.type()==='error' || m.type()==='warning') errs.push(`console.${m.type()}: ${m.text()}`); });
    p.on('pageerror', e => errs.push('pageerror: ' + e.message));
    p.on('requestfailed', r => errs.push('requestfailed: ' + r.url() + ' ' + (r.failure()||{}).errorText));
    p.on('response', r => { if (r.status() >= 400) errs.push('http ' + r.status() + ' ' + r.url()); });
    const t0 = Date.now();
    await p.goto('http://127.0.0.1:8000/index.html', { waitUntil: 'networkidle' });
    console.log(`PAGE ${vp.n} load_ms=${Date.now()-t0}`);
    for (const tab of ['overview','trend','alloc','market','log']) {
      await p.evaluate(t => switchTab(t), tab);
      await p.waitForTimeout(1200);
      const info = await p.evaluate(t => {
        const el = document.getElementById('tab-'+t);
        const sw = document.documentElement.scrollWidth, cw = document.documentElement.clientWidth;
        const empty = [...el.querySelectorAll('canvas')].filter(c => c.offsetParent && (c.width===0||c.height===0)).length;
        const miss = [...el.querySelectorAll('.miss')].length;
        const badges = [...el.querySelectorAll('.date-badge')].map(x=>x.textContent.trim()).slice(0,40);
        return {h: el.scrollHeight, overflowX: sw>cw+2 ? sw-cw : 0, emptyCanvas: empty, miss, badges};
      }, tab);
      console.log(`PAGE ${vp.n} tab=${tab} ${JSON.stringify(info)}`);
    }
    const ts = await p.evaluate(() => document.getElementById('tsStamp') && document.getElementById('tsStamp').textContent);
    console.log(`PAGE ${vp.n} tsStamp=${ts}`);
    await p.screenshot({ path: `shot-${vp.n}.png`, fullPage: false });
    [...new Set(errs)].forEach(e => console.log(`PAGE ${vp.n} ERR ${e}`));
    await p.close();
  }
  await b.close();
})();
