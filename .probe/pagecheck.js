const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  for (const vp of [{w:1366,h:900,n:'desktop'},{w:390,h:844,n:'mobile'}]) {
    const ctx = await b.newContext({ viewport: { width: vp.w, height: vp.h }, serviceWorkers: 'block' });
    const p = await ctx.newPage();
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
      if (tab==='market') {
        await p.evaluate(() => document.querySelectorAll('#tab-market details').forEach(d => d.open = true));
        await p.evaluate(() => { if (window.initTechFlow) initTechFlow(); });
        await p.waitForTimeout(1500);
      }
      const info = await p.evaluate(t => {
        const el = document.getElementById('tab-'+t);
        const sw = document.documentElement.scrollWidth, cw = document.documentElement.clientWidth;
        const empty = [...el.querySelectorAll('canvas')].filter(c => c.offsetParent && (c.width===0||c.height===0)).length;
        const miss = [...el.querySelectorAll('.miss')].map(x=>x.textContent.trim().slice(0,60)).slice(0,8);
        const badges = [...el.querySelectorAll('.date-badge')].map(x=>x.textContent.trim()).slice(0,40);
        const wide = [];
        el.querySelectorAll('*').forEach(x => { const r = x.getBoundingClientRect(); if (r.width && r.right > cw + 1) {
          let a = x.parentElement, clipped = false;
          while (a && a !== document.body) { const cs = getComputedStyle(a); if (/(auto|scroll|hidden)/.test(cs.overflowX) && a.getBoundingClientRect().right <= cw + 1) { clipped = true; break; } a = a.parentElement; }
          if (!clipped) wide.push(x.tagName + (x.id ? '#'+x.id : '') + '.' + String(x.className).slice(0,30) + ' right=' + Math.round(r.right) + ' ' + (x.textContent||'').trim().slice(0,30));
        }});
        return {h: el.scrollHeight, overflowX: sw>cw+2 ? sw-cw : 0, emptyCanvas: empty, miss, badges, wide: wide.slice(-8)};
      }, tab);
      console.log(`PAGE ${vp.n} tab=${tab} ${JSON.stringify(info)}`);
    }
    if (vp.n==='desktop') {
      const txt = await p.evaluate(() => ['tsCn','tsAsia','tsUs','tsAsofBar','tsNav','tsBody','tsReports','tsAnns','tsRadarAsof','tsEtf','tsHk','tsSectors','tsWatchTitle','watchGrid','tsFlowAsof','tfTodayNote','tfWindowNote','tsQdii','dataAsof','tsFooter'].map(id => { const e = document.getElementById(id); return id + ': ' + (e ? e.innerText.replace(/\s+/g,' ').slice(0,700) : 'MISSING'); }));
      txt.forEach(t => console.log('TEXT ' + t));
    }
    if (vp.n==='mobile') {
      await p.evaluate(() => switchTab('overview'));
      await p.waitForTimeout(800);
      const wide = await p.evaluate(() => { document.querySelectorAll('details').forEach(d=>d.open=true); const cw = document.documentElement.clientWidth, out = [];
        document.querySelectorAll('body *').forEach(x => { const r = x.getBoundingClientRect(); if (r.width && r.right > cw + 1 && x.offsetParent !== null) if(x.tagName!=='SPAN')out.push(x.tagName + (x.id?'#'+x.id:'') + '.' + String(x.className).slice(0,40) + ' L=' + Math.round(r.left) + ' R=' + Math.round(r.right) + ' pos=' + getComputedStyle(x).position + ' ' + (x.textContent||'').trim().slice(0,25)); });
        return out.slice(0,25); });
      wide.forEach(w => console.log('WIDE ' + w));
    }
    await p.evaluate(() => switchTab('market'));
    await p.waitForTimeout(800);
    await p.screenshot({ path: `shot-${vp.n}.png`, fullPage: false });
    [...new Set(errs)].forEach(e => console.log(`PAGE ${vp.n} ERR ${e}`));
    await ctx.close();
  }
  await b.close();
})();
