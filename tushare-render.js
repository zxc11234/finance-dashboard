/* 把 tushare-data.js（scripts/fetch_tushare.py 生成）渲染到看板的行情、净值、资金流、研报、公告等区块。
   页面里每个由这里填写的区块都有一个 data-ts 容器；没有数据时显示原因，不留旧数字。 */
(function(){
  'use strict';
  var D = null;

  function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function isNum(v){return v!=null&&!isNaN(v);}
  function sign(v){return v>0?'+':(v<0?'−':'');}
  function cls(v){return !isNum(v)?'muted':(v>0?'green':(v<0?'red':'muted'));}
  function pctTxt(v){return isNum(v)?sign(v)+Math.abs(v).toFixed(2)+'%':'—';}
  function pctSpan(v){return '<span class="'+cls(v)+'">'+pctTxt(v)+'</span>';}
  function fmt(v,d){if(!isNum(v))return '—';return Number(v).toLocaleString('en-US',{minimumFractionDigits:d==null?2:d,maximumFractionDigits:d==null?2:d});}
  function md(d){return d?String(d).slice(5).replace('-','/'):'';}
  function $(id){return document.getElementById(id);}
  function set(id,html){var el=$(id);if(el)el.innerHTML=html;}
  function sec(k){var s=D&&D[k];return s&&s.ok?s:null;}
  function staleNote(s){return s&&s.stale?'<p class="us-note amber">这一块本次没有取到（'+esc(s.stale_error)+'），下面沿用 '+esc(s.stale_since||'上次')+' 的数据。</p>':'';}
  function missNote(name,k){var s=D&&D[k];var why=s&&s.error?'：'+esc(s.error):'';return '<p class="miss">— '+esc(name)+'没有取到'+why+'</p>';}
  function latestDate(items){var d='';(items||[]).forEach(function(it){if(it.date&&it.date>d)d=it.date;});return d;}
  function badge(date,src){return date?'<span class="date-badge" data-ts-asof="'+esc(date)+'">'+esc(src||'tushare')+' · '+esc(date)+'</span>':'';}
  function idxCell(it,showDate){
    if(!it||it.missing)return '<div class="idx-cell"><div class="k">'+esc(it&&it.name)+'</div><div class="v">—</div><div class="c muted">近期无数据</div></div>';
    return '<div class="idx-cell"><div class="k">'+esc(it.name)+(showDate?' · '+esc(md(it.date)):'')+'</div><div class="v">'+fmt(it.close)+'</div><div class="c">'+pctSpan(it.pct)+'</div></div>';
  }
  function grid(items,showDateFor){
    var d=latestDate(items);
    return '<div class="idx-grid">'+(items||[]).map(function(it){return idxCell(it,showDateFor||(it.date&&it.date!==d));}).join('')+'</div>';
  }
  function usCard(it){
    if(!it||it.missing)return '<div class="us-card"><div class="us-label">'+esc(it&&it.name)+'</div><div class="us-value">—</div><div class="us-change muted">近期无数据</div></div>';
    return '<div class="us-card"><div class="us-label">'+esc(it.name)+' · '+esc(md(it.date))+'</div><div class="us-value">'+fmt(it.close)+'</div><div class="us-change '+cls(it.pct)+'">'+pctTxt(it.pct)+'</div></div>';
  }
  function ohlc(it,d){
    if(!it||it.missing||!isNum(it.close))return '';
    return esc(it.name)+'开 '+fmt(it.open,d)+' / 高 '+fmt(it.high,d)+' / 低 '+fmt(it.low,d)+'，收 '+fmt(it.close,d)+'（'+sign(it.change)+fmt(Math.abs(it.change),d)+'，'+pctTxt(it.pct)+'）';
  }
  function turnoverLine(cn){
    var t=(cn.turnover||[])[0],p=(cn.turnover||[])[1];
    if(!t)return cn.turnover_error?'两市成交没有取到：'+esc(cn.turnover_error)+'。':'';
    var s=esc(t.date)+' 两市成交 '+fmt(t.total)+' 亿元（沪市 '+fmt(t.sh)+' + 深市 '+fmt(t.sz)+'）';
    if(p){var diff=t.total-p.total;s+='，较 '+esc(md(p.date))+' 的 '+fmt(p.total)+' 亿元'+(diff>=0?'放量 ':'缩量 ')+fmt(Math.abs(diff))+' 亿元';}
    return s+'。';
  }
  function byRegion(r){var g=sec('global_indices');return g?(g.items||[]).filter(function(x){return x.region===r;}):[];}

  /* ---------- 市场·高级：收盘面板 ---------- */
  function renderCn(){
    var cn=sec('cn_indices');
    if(!cn){set('tsCn','<div class="us-panel-title">A股收盘</div>'+missNote('A 股指数','cn_indices'));set('tsRadarCn','<h2 style="margin-bottom:8px">A 股指数</h2>'+missNote('A 股指数','cn_indices'));return;}
    var d=latestDate(cn.items);
    var notes=(cn.items||[]).map(function(it){return ohlc(it);}).filter(Boolean).join('；');
    set('tsCn','<div class="us-panel-title">A股 '+esc(d)+' 收盘 '+badge(d)+'</div>'+grid(cn.items)+staleNote(cn)+
      '<p class="us-note">'+turnoverLine(cn)+'</p>'+(notes?'<div class="us-note">'+notes+'。</div>':''));
    set('tsRadarCn','<h2 style="margin-bottom:8px">A 股指数 <span style="font-size:.7rem;color:var(--muted)">· '+esc(d)+' 收盘 · 与上方收盘条相同</span></h2>'+grid(cn.items)+
      '<p style="font-size:.72rem;color:var(--muted);margin-top:8px">'+turnoverLine(cn)+'</p>');
  }
  function renderAsia(){
    var items=byRegion('asia');
    if(!items.length){set('tsAsia','<div class="us-panel-title">亚洲收盘</div>'+missNote('境外指数','global_indices'));return;}
    var d=latestDate(items);
    set('tsAsia','<div class="us-panel-title">亚洲 '+esc(d)+' 收盘 '+badge(d)+'</div>'+grid(items)+staleNote(D.global_indices)+
      '<div class="us-note">'+items.map(function(it){return ohlc(it);}).filter(Boolean).join('；')+'。各市场按自己的交易日，日期不同时卡片上会标出。</div>');
  }
  function usItems(){
    var idx=byRegion('us'),st=sec('us_stocks'),ex=sec('us_extra');
    var extra=ex?(ex.items||[]):[];
    // 指数放前面：道指、标普、纳指、纳指100、费城半导体、VIX，然后是个股和 ETF
    var exIdx=extra.filter(function(x){return x.code==='NDX'||x.code==='SOX'||x.code==='VIX';});
    var exEtf=extra.filter(function(x){return !(x.code==='NDX'||x.code==='SOX'||x.code==='VIX');});
    return {idx:idx,extraIdx:exIdx,stocks:st?(st.items||[]):[],etfs:exEtf,extra:extra};
  }
  function extraNote(u){
    var ex=D&&D.us_extra;
    if(!ex)return '';
    if(!ex.ok)return '<p class="miss">— 费城半导体、纳指100、VIX、SMH、SOXX、KWEB 没有取到：'+esc(ex.error)+'</p>';
    var srcs={};u.extra.forEach(function(it){if(!it.missing)(srcs[it.src]=srcs[it.src]||[]).push(it.name.replace(/ (SMH|SOXX|KWEB)$/,' $1'));});
    var miss=u.extra.filter(function(it){return it.missing;}).map(function(it){return it.name;});
    var parts=Object.keys(srcs).map(function(k){return srcs[k].join('、')+'来自'+k;});
    return ' tushare 没有的品种从公开网站取：'+parts.join('；')+'。'+(miss.length?'这次没取到：'+miss.join('、')+'。':'')+(ex.stale?' 这些沿用了 '+esc(ex.stale_since)+' 的数据。':'');
  }
  function renderUs(){
    var u=usItems(),all=u.idx.concat(u.extraIdx,u.stocks,u.etfs);
    if(!all.length){set('tsUs','<div class="us-panel-title">美股收盘</div>'+missNote('美股','global_indices'));set('tsRadarUs','');return;}
    var d=latestDate(all);
    var src=u.extra.length?'tushare + 公开网站':'tushare';
    var cards='<div class="us-cards">'+all.map(usCard).join('')+'</div>';
    var note='<div class="us-note">美东 '+esc(d)+' 常规时段收盘。'+u.idx.concat(u.extraIdx).map(function(it){return ohlc(it);}).filter(Boolean).join('；')+'。'+extraNote(u)+'</div>';
    set('tsUs','<div class="us-panel-title">美股 '+esc(d)+' 收盘 '+badge(d,src)+'</div>'+cards+staleNote(D.us_stocks)+note);
    set('tsRadarUs','<div class="us-panel-title">美东 '+esc(d)+' 常规时段收盘 · 与上方收盘卡相同 '+badge(d,src)+'</div>'+cards);
  }
  function renderAsofBars(){
    var cn=sec('cn_indices'),u=usItems(),nav=sec('fund_nav');
    var cnD=cn?latestDate(cn.items):'—',usD=latestDate(u.idx.concat(u.stocks,u.extra))||'—';
    var navA='—',navQ='—';
    if(nav){navA=latestDate((nav.items||[]).filter(function(x){return x.group==='holding';}))||'—';navQ=latestDate((nav.items||[]).filter(function(x){return x.group==='watch';}))||'—';}
    set('tsAsofBar','<div><strong>行情更新 '+esc(D.generated_at)+'</strong> · Asia/Shanghai · 数据源 tushare 和公开网站 · A股 '+esc(cnD)+' · 美股 '+esc(usD)+'</div>'+
      '<div class="asof-sub">收盘面板、净值、资金流、研报和公告每个工作日北京时间 16:30 和次日 06:30 自动更新。持仓基金净值日 '+esc(navA)+'，QDII 净值日 '+esc(navQ)+'。要闻速览是手写整理，按各条自己的日期读。收益簿 KPI 和持仓截图不从 tushare 来，仍以各自标注的日期为准。</div>');
    var etf=sec('etfs'),hk=sec('hk_stocks'),tf=sec('techflow');
    set('tsRadarAsof','<div><strong>市场雷达</strong> · A股 '+esc(cnD)+' · 美股 '+esc(usD)+' · ETF '+esc(etf?latestDate(etf.items):'—')+' · 港股 '+esc(hk?latestDate(hk.items):'—')+' · 五板块 '+esc(tf?tf.as_of:'—')+'</div>'+
      '<div class="asof-sub">本折叠里的行情和上方面板是同一次更新，主要来自 tushare；费城半导体、VIX、纳指100、美股 ETF 和超限时的港股个股来自公开网站，卡片下方注明了来源。产业链图和医药代码目录是手写的，不随行情更新。</div>');
    // 页头「数据时点」
    var m=$('asofMarket');
    if(m&&cn){m.setAttribute('data-asof',cnD);clearStale(m);var t=m.querySelector('.asof-date');if(t)t.textContent='A股 '+md(cnD)+' · 美股 '+md(usD)+' · tushare';}
    var q=$('asofQdii');
    if(q&&nav&&navQ!=='—'){q.setAttribute('data-asof',navQ);clearStale(q);var t2=q.querySelector('.asof-date');if(t2)t2.textContent='QDII 官方净值 '+md(navQ)+' · tushare';}
  }
  function clearStale(el){el.classList.remove('stale');var f=el.querySelector('.asof-flag');if(f)f.remove();}

  /* ---------- 净值 ---------- */
  function navTable(items){
    return '<table class="nav-mini"><thead><tr><th style="text-align:left">代码</th><th style="text-align:left">基金</th><th>净值日</th><th>单位净值</th><th>日涨跌</th></tr></thead><tbody>'+
      items.map(function(it){return '<tr><td>'+esc(it.code)+'</td><td style="text-align:left;white-space:normal">'+esc(it.name)+(it.group==='watch'?' <span class="news-meta">· 关注</span>':'')+'</td><td>'+(it.missing?'—':esc(md(it.date)))+'</td><td>'+(isNum(it.nav)?Number(it.nav).toFixed(4):'—')+'</td><td>'+pctSpan(it.pct)+'</td></tr>';}).join('')+'</tbody></table>';
  }
  function renderNav(){
    var nav=sec('fund_nav');
    if(!nav){set('tsNav','<h3>持仓净值 / 已公布单位净值</h3>'+missNote('基金净值','fund_nav'));return;}
    var items=nav.items||[],d=latestDate(items);
    set('tsNav','<h3>持仓净值 / 已公布单位净值 '+badge(d)+' <span class="news-meta">· 不是盘中估值 · 不重估已确认市值</span></h3>'+staleNote(nav)+navTable(items)+
      '<p style="font-size:.72rem;color:var(--muted);margin-top:8px">持仓基金按「当前持仓明细」自动列出，已赎回的不列；标「关注」的是不在当前持仓里的 QDII 等基金。日涨跌按复权净值和上一个公布日计算，QDII 通常比 A 股基金晚一天公布。</p>');
  }
  function renderQdii(){
    var nav=sec('fund_nav');
    if(!nav){set('tsQdii','<h3>QDII 净值延迟看板</h3>'+missNote('基金净值','fund_nav'));return;}
    var cn=sec('cn_indices'),last=cn?latestDate(cn.items):'';
    var hold=(nav.items||[]).filter(function(x){return x.group==='holding';});
    var watch=(nav.items||[]).filter(function(x){return x.group==='watch';});
    var holdD=latestDate(hold),qD=latestDate(watch);
    function row(it){
      var lag='';
      if(!it.missing&&last){lag=it.date>=last?'已到 '+md(last):'晚于 A 股收盘日 '+md(last);}
      var lagCls=it.missing?'amber':(it.date>=last?'green':'amber');
      return '<div class="lag-row"><div class="lag-name">'+esc(it.name)+'</div><div class="lag-bar"><span class="lag-fill">净值日 '+(it.missing?'—':esc(md(it.date)))+'</span><span class="lag-nav">'+(isNum(it.nav)?Number(it.nav).toFixed(4):'—')+'</span></div><div class="lag-status '+lagCls+'">'+pctTxt(it.pct)+(lag?' · '+lag:'')+'</div></div>';
    }
    set('tsQdii','<h3>QDII 净值延迟看板 '+badge(qD||holdD)+'</h3>'+staleNote(nav)+watch.map(row).join('')+
      '<div style="font-size:0.7rem;color:var(--muted);margin-top:6px">💡 tushare 已公布单位净值，不是盘中估值，不改收益簿，也不重估已确认市值。持仓 A 股基金最新净值日 <strong>'+esc(holdD||'—')+'</strong>，上面几只 QDII 最新净值日 <strong>'+esc(qD||'—')+'</strong>。嘉实全球产业升级、建信新兴市场 C 账户已无份额，这里只作参考。</div>');
  }

  /* ---------- 雷达明细 ---------- */
  function renderEtf(){
    var s=sec('etfs');
    if(!s){set('tsEtf','<h2 style="margin-bottom:8px">ETF</h2>'+missNote('ETF 行情','etfs'));return;}
    var d=latestDate(s.items);
    var items=(s.items||[]).map(function(it){var x={};for(var k in it)x[k]=it[k];x.name=(it.short||'')+' '+it.name;return x;});
    set('tsEtf','<h2 style="margin-bottom:8px">ETF <span style="font-size:.7rem;color:var(--muted)">· '+esc(d)+' 收盘</span> '+badge(d)+'</h2>'+staleNote(s)+
      '<div class="idx-grid">'+items.map(function(it){var c=idxCell(it,it.date&&it.date!==d);return c.replace('<div class="v">'+fmt(it.close)+'</div>','<div class="v">'+fmt(it.close,3)+'</div>');}).join('')+'</div>');
  }
  function renderHk(){
    var s=sec('hk_stocks');
    var idx=byRegion('asia').filter(function(x){return x.code==='HSI'||x.code==='HKTECH';});
    if(!s&&!idx.length){set('tsHk','<h2 style="margin-bottom:8px">港股</h2>'+missNote('港股行情','hk_stocks'));return;}
    var items=idx.concat(s?s.items:[]);
    var d=latestDate(items);
    var web=s&&s.source&&s.source!=='tushare';
    var intraday=web&&(s.items||[]).some(function(it){return !it.missing&&it.closed===false;});
    var when=intraday?'盘中 '+esc(((s.items||[]).filter(function(it){return it.time;})[0]||{}).time||''):'收盘';
    var src=web?'tushare + '+s.source:'tushare';
    var note='涨跌相对各自前收。恒生指数和恒生科技来自 tushare。';
    if(web)note+='港股个股这次来自'+esc(s.source)+'，因为 tushare 港股接口没有取到（'+esc(s.tushare_error||'')+'）。tushare 这个接口每天只能调 5 次。';
    set('tsHk','<h2 style="margin-bottom:8px">港股 <span style="font-size:.7rem;color:var(--muted)">· '+esc(d)+' '+when+'</span> '+badge(d,src)+'</h2>'+(s?staleNote(s):missNote('港股个股','hk_stocks'))+grid(items)+
      '<p style="font-size:.72rem;color:var(--muted);margin-top:8px">'+note+'</p>');
  }
  function renderSectors(){
    var tf=sec('techflow');
    if(!tf){set('tsSectors','<h2>五板块</h2>'+missNote('板块资金流','techflow'));return;}
    var rows=Object.keys(tf.sectors||{}).map(function(name){
      var ser=tf.sectors[name].series||[],last=ser[ser.length-1]||{};
      var sum=function(a){return a.reduce(function(s,x){return s+(x.main||0);},0);};
      var d5=sum(ser.slice(-5)),d10=sum(ser);
      return '<tr><td>'+esc(name)+'</td><td class="'+cls(last.pct)+'">'+pctTxt(last.pct)+'</td><td class="'+cls(last.main)+'">'+sign(last.main)+fmt(Math.abs(last.main||0))+'</td><td class="'+cls(d5)+'">'+sign(d5)+fmt(Math.abs(d5))+'</td><td class="'+cls(d10)+'">'+sign(d10)+fmt(Math.abs(d10))+'</td></tr>';
    }).join('');
    set('tsSectors','<h2>五板块 '+badge(tf.as_of)+' <span style="font-size:.7rem;color:var(--muted)">· 东财行业资金流 · 亿元</span></h2>'+staleNote(tf)+
      '<table class="radar-table"><thead><tr><th>行业</th><th>'+esc(md(tf.as_of))+' 涨跌</th><th>'+esc(md(tf.as_of))+' 主力</th><th>近5日主力</th><th>近10日主力</th></tr></thead><tbody>'+rows+'</tbody></table>'+
      '<p style="font-size:.72rem;color:var(--muted);margin-top:8px">近10日窗口 '+esc(tf.window[0])+' 至 '+esc(tf.window[1])+'。主力 = 超大单 + 大单净额。</p>');
  }
  window.tsPatchWatch=function(stocks){
    var st=sec('us_stocks');if(!st)return stocks;
    var map={};(st.items||[]).forEach(function(it){map[it.code]=it;});
    var names={NVDA:'英伟达',MU:'美光',AMD:'AMD',TSM:'台积电',AVGO:'博通',GOOGL:'谷歌A类'};
    return stocks.map(function(s){var it=map[s.sym];if(!it||it.missing)return s;return {sym:s.sym,name:(names[s.sym]||s.sym)+' · '+md(it.date),price:it.close,chg:isNum(it.pct)?Number(it.pct):null,funds:s.funds};});
  };
  function renderWatchTitle(){
    var st=sec('us_stocks');var el=$('tsWatchTitle');
    if(el&&st)el.innerHTML='美股重仓报价 <span style="font-size:.7rem;color:var(--muted)">· '+esc(latestDate(st.items))+' 收盘 · tushare</span>';
    var g=$('watchGrid');if(g&&g.innerHTML&&typeof window.renderWatchGrid==='function')window.renderWatchGrid();
  }

  /* ---------- 科技资金流：把 tushare 日序喂给原有图表 ---------- */
  function renderTechflow(){
    var tf=sec('techflow');
    if(!tf)return;
    try{
      if(typeof DATA==='object'&&tf.sectors&&Object.keys(tf.sectors).length){
        Object.keys(DATA).forEach(function(k){delete DATA[k];});
        Object.keys(tf.sectors).forEach(function(k){DATA[k]=tf.sectors[k];});
      }
      if(typeof TF_SINA==='object'){
        TF_SINA.as_of=tf.as_of;
        ['industry_tech','concept_tech','industry_top10','industry_bottom10'].forEach(function(k){if(tf[k]&&tf[k].length)TF_SINA[k]=tf[k];});
      }
    }catch(e){console.error(e);return;}
    var w=esc(tf.window[0])+' 至 '+esc(tf.window[1]);
    document.querySelectorAll('[data-ts-flow-asof]').forEach(function(el){el.textContent=tf.as_of+(tf.stale?' · 沿用上次':'');});
    document.querySelectorAll('[data-ts-flow-window]').forEach(function(el){el.textContent=tf.window[0]+' 至 '+tf.window[1];});
    document.querySelectorAll('[data-ts-flow-last]').forEach(function(el){el.textContent=md(tf.as_of);});
    set('tsFlowAsof','<div><strong>科技资金流 · 截至 '+esc(tf.as_of)+'</strong> · tushare moneyflow_ind_dc（东财板块） · 单位：亿元</div>'+
      '<div class="asof-sub">行业和概念截面是 '+esc(tf.as_of)+' 当日；五板块日序是近 '+(tf.sectors&&tf.sectors['半导体']?tf.sectors['半导体'].series.length:'')+' 个交易日（'+w+'）。「领涨」列是东财在该板块下列出的代表个股。</div>');
    var sum=$('tsFlowSummary');if(sum)sum.textContent='截至 '+md(tf.as_of)+' · tushare';
    if(window.tfInited&&typeof initTechFlow==='function'){window.tfInited=false;initTechFlow();}
  }
  window.tsFlowNotes=function(){
    var tf=sec('techflow');if(!tf)return null;
    var ind=(tf.industry_tech||[]).slice(),con=(tf.concept_tech||[]).slice();
    var semi=tf.sectors&&tf.sectors['半导体']?tf.sectors['半导体'].series:[];
    var s10=semi.reduce(function(s,x){return s+(x.main||0);},0),last=semi[semi.length-1];
    var f=function(v){return (v>0?'+':(v<0?'−':''))+Math.abs(v).toFixed(2);};
    return {
      today:tf.as_of+' 科技相关行业里 '+(ind[0]?ind[0].name+' '+f(ind[0].net_yi)+' 亿居前':'')+(ind.length>1?'，'+ind[ind.length-1].name+' '+f(ind[ind.length-1].net_yi)+' 亿居后':'')+'。'+(con[0]?'科技概念流入居前：'+con.slice(0,3).map(function(r){return r.name+' '+f(r.net_yi);}).join('、')+' 亿。':''),
      window:'近 '+semi.length+' 个交易日（'+tf.window[0]+' 至 '+tf.window[1]+'）半导体主力累计 '+f(s10)+' 亿'+(last?'，'+md(tf.as_of)+' 当日 '+f(last.main)+' 亿':'')+'。'
    };
  };

  /* ---------- 研报、公告、快讯 ---------- */
  function renderReports(){
    var s=sec('reports');
    if(!s){set('tsReports','<h3>机构研报精选</h3>'+missNote('研报','reports'));return;}
    var items=s.items||[],d=latestDate(items);
    var list=items.map(function(r){
      var title=r.url?'<a class="news-title" href="'+esc(r.url)+'" target="_blank" rel="noopener noreferrer">'+esc(r.title)+'</a>':'<span class="news-title">'+esc(r.title)+'</span>';
      return '<div class="news-item"><span class="news-time">'+esc(md(r.date))+'</span>'+title+'<span class="news-src">'+esc(r.inst)+'</span>'+(r.holding?'<span class="pill pill-fund">持仓股</span>':(r.ind?'<span class="news-src">'+esc(r.ind)+'</span>':''))+'</div>';
    }).join('');
    set('tsReports','<h3>机构研报精选 '+badge(d)+' <span class="news-meta">· 近 '+esc(s.days)+' 个交易日 · 只列持仓穿透个股和科技、医药相关行业</span></h3>'+staleNote(s)+
      (items.length?list:'<p class="miss">— 近几个交易日没有相关研报</p>')+
      '<p style="font-size:.72rem;color:var(--muted);margin-top:8px">标题和机构来自 tushare research_report，链接是研报 PDF。只是列出，没有逐篇读过，不代表观点被采纳。</p>');
  }
  function renderAnns(){
    var s=sec('anns');
    if(!s){set('tsAnns',missNote('公司公告','anns'));return;}
    var items=s.items||[];
    var list=items.map(function(a){
      var title=a.url?'<a class="news-title" href="'+esc(a.url)+'" target="_blank" rel="noopener noreferrer">'+esc(a.title)+'</a>':'<span class="news-title">'+esc(a.title)+'</span>';
      return '<div class="news-item"><span class="news-time">'+esc(md(a.date))+'</span><span class="news-src">'+esc(a.name)+'</span>'+title+'</div>';
    }).join('');
    set('tsAnns','<h4 style="margin:4px 0 8px">持仓穿透个股公告 · 近 '+esc(s.days)+' 个交易日 '+badge(latestDate(items))+'</h4>'+staleNote(s)+
      (items.length?list:'<p class="miss">— 近 '+esc(s.days)+' 个交易日 '+esc((s.stocks||[]).join('、'))+' 没有新公告</p>')+
      '<h4 style="margin:14px 0 8px">手写整理的事件</h4>');
  }
  function hsgtLine(){
    var s=D&&D.hsgt;
    if(!s)return '';
    if(!s.ok)return '<p class="miss">— 北向资金没有取到：'+esc(s.error)+'</p>';
    var it=s.items||[],t=it[0],p=it[1];
    if(!t)return '';
    var avg=it.slice(0,5).reduce(function(a,x){return a+x.total;},0)/Math.min(5,it.length);
    return '<p class="us-note">'+esc(t.date)+' 北向资金成交 '+fmt(t.total)+' 亿元（沪股通 '+fmt(t.hgt)+' + 深股通 '+fmt(t.sgt)+'）'+
      (p?'，较 '+esc(md(p.date))+' 的 '+fmt(p.total)+' 亿元'+(t.total>=p.total?'增加 ':'减少 ')+fmt(Math.abs(t.total-p.total))+' 亿元':'')+
      '，近 '+Math.min(5,it.length)+' 日平均 '+fmt(avg)+' 亿元。交易所 2024 年 8 月起不再公布北向每日净买入，所以这里看成交额。'+(s.stale?'（沿用 '+esc(s.stale_since)+'）':'')+'</p>';
  }
  function fxLine(){
    var s=D&&D.fx;
    if(!s)return '';
    if(!s.ok)return '<p class="miss">— 人民币汇率没有取到：'+esc(s.error)+'</p>';
    var bits=[];
    var fx=s.fixing;
    if(fx&&(fx.items||[]).length){
      var usd=fx.items.filter(function(x){return x.pair==='USD/CNY';})[0];
      var rest=fx.items.filter(function(x){return x.pair!=='USD/CNY';});
      if(usd){var bp=usd.bp;bits.push(esc(fx.date)+' 美元兑人民币中间价 '+Number(usd.price).toFixed(4)+(isNum(bp)&&bp!==0?'（'+(bp>0?'调高 ':'调低 ')+Math.abs(bp)+' 个基点，人民币'+(bp>0?'走弱':'走强')+'）':'（与上日持平）'));}
      if(rest.length)bits.push(rest.map(function(x){return x.name+' '+Number(x.price).toFixed(4);}).join('，'));
    }
    var cnh=s.cnh;
    if(cnh&&cnh.length){var a=cnh[0],b=cnh[1];bits.push(esc(a.date)+' 离岸人民币（美元/离岸人民币）收 '+Number(a.close).toFixed(4)+(b?'，前一日 '+Number(b.close).toFixed(4):''));}
    if(!bits.length)return '';
    return '<p class="us-note">汇率：'+bits.join('；')+'。中间价来自中国外汇交易中心，离岸人民币来自 tushare。QDII 基金按人民币计价，人民币走弱时美元资产折算成人民币会多一些。'+(s.errors&&s.errors.length?' 这次没取到：'+esc(s.errors.join('；'))+'。':'')+'</p>';
  }
  function renderNews(){
    var nw=sec('news');
    var h='';
    var mg=sec('margin');
    if(mg&&(mg.items||[]).length){
      var t=mg.items[0],p=mg.items[1];
      h+='<p class="us-note">'+esc(t.date)+' 两融余额 '+fmt(t.rzrqye_yi)+' 亿元，其中融资余额 '+fmt(t.rzye_yi)+' 亿元'+(p?'，较 '+esc(md(p.date))+' '+(t.rzye_yi>=p.rzye_yi?'增加 ':'减少 ')+fmt(Math.abs(t.rzye_yi-p.rzye_yi))+' 亿元':'')+'。</p>';
    }
    h+=hsgtLine()+fxLine();
    h+='<h3 style="margin:10px 0 8px">快讯 · 近 24 小时</h3>';
    if(nw){
      var items=nw.items||[];
      if(!items.length)h+='<p class="us-note">近 24 小时没有快讯。</p>';
      var row=function(it){var txt=it.title||it.content;var extra=it.title&&it.content?'<div class="news-meta" style="width:100%">'+esc(it.content)+'</div>':'';return '<div class="news-item"><span class="news-time">'+esc(String(it.time).slice(5,16))+'</span><span class="news-title">'+esc(txt)+'</span>'+extra+'</div>';};
      h+=items.slice(0,10).map(row).join('');
      if(items.length>10)h+='<details class="collap"><summary>更多快讯 '+(items.length-10)+' 条<span class="chev">▶</span></summary><div class="collap-body">'+items.slice(10).map(row).join('')+'</div></details>';
      h+=staleNote(nw)+'<p class="us-note">来源：tushare 新闻快讯（'+esc(nw.src)+'）。快讯是媒体原文摘录，没有逐条核实。</p>';
    }else h+=missNote('快讯','news');
    set('tsBody',h);
  }

  function renderAll(data){
    D=data;
    var stamp=$('tsStamp');
    if(!D){
      if(stamp)stamp.textContent='尚未生成';
      var msg='<p class="miss">— 还没有 tushare 数据。在仓库 Settings → Secrets and variables → Actions 添加 TUSHARE_TOKEN 后，到 Actions 运行「Update tushare data」。</p>';
      ['tsBody','tsCn','tsAsia','tsUs','tsAsofBar','tsNav','tsQdii','tsRadarUs','tsRadarAsof','tsRadarCn','tsEtf','tsHk','tsSectors','tsReports','tsFlowAsof'].forEach(function(id){set(id,msg);});
      return;
    }
    if(stamp)stamp.textContent='更新于 '+D.generated_at+' 北京时间';
    var ft=$('tsFooter');if(ft)ft.textContent='最近一次 '+D.generated_at+' 北京时间';
    [renderNews,renderCn,renderAsia,renderUs,renderAsofBars,renderNav,renderQdii,renderEtf,renderHk,renderSectors,renderWatchTitle,renderTechflow,renderReports,renderAnns].forEach(function(fn){
      try{fn();}catch(e){console.error('tushare render',fn.name,e);}
    });
  }

  var s=document.createElement('script');
  s.src='tushare-data.js?t='+Date.now();
  s.onload=function(){renderAll(window.TUSHARE_DATA||null);};
  s.onerror=function(){renderAll(null);};
  document.head.appendChild(s);
})();
