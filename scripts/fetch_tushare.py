#!/usr/bin/env python3
"""Pull market data from tushare and write tushare-data.js for the dashboard.

The token is read from the TUSHARE_TOKEN environment variable (a GitHub
Actions secret in CI). It is never written to any file.

Each dataset is fetched on its own. If one interface fails (for example the
account lacks the points or permission for it, or hits a rate limit), that
section keeps the previous run's data marked as stale when there is any, or
records the error message, and the other sections are still written.

Items tushare does not carry (PHLX semiconductor index, Nasdaq-100, VIX,
SMH, SOXX, the CNY central parity, and Hong Kong stocks when hk_daily is over
its daily limit) come from public websites through scripts/web_sources.py.

Only the Python standard library is used.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import web_sources  # noqa: E402  公开网站上的补充行情
from web_sources import WebError  # noqa: E402

API_URL = os.environ.get("TUSHARE_API_URL", "https://api.tushare.pro")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_FILE = os.path.join(ROOT, "tushare-data.js")
INDEX_HTML = os.path.join(ROOT, "index.html")
BJT = timezone(timedelta(hours=8))

# A 股指数（index_daily）
CN_INDICES = [
    ("000001.SH", "上证指数"),
    ("399001.SZ", "深证成指"),
    ("399006.SZ", "创业板指"),
    ("000688.SH", "科创50"),
    ("000300.SH", "沪深300"),
    ("000016.SH", "上证50"),
]

# 境外指数（index_global）。费城半导体、VIX、纳斯达克100 在 index_global 里没有数据。
GLOBAL_INDICES = [
    ("N225", "日经225", "asia"),
    ("KS11", "韩国综指", "asia"),
    ("HSI", "恒生指数", "asia"),
    ("HKTECH", "恒生科技", "asia"),
    ("DJI", "道琼斯", "us"),
    ("SPX", "标普500", "us"),
    ("IXIC", "纳斯达克", "us"),
]

# 美股个股（us_daily）。美股 ETF（SMH、SOXX、KWEB 等）在 us_daily 里没有数据。
US_STOCKS = [
    ("NVDA", "英伟达"),
    ("MU", "美光科技"),
    ("AMD", "AMD"),
    ("TSM", "台积电"),
    ("AVGO", "博通"),
    ("GOOGL", "谷歌A类"),
]

# 场内 ETF（fund_daily）
ETFS = [
    ("512480.SH", "半导体ETF"),
    ("512760.SH", "芯片ETF国泰"),
    ("159995.SZ", "芯片ETF华夏"),
    ("588200.SH", "科创芯片ETF嘉实"),
    ("588000.SH", "科创50ETF"),
    ("515000.SH", "科技ETF"),
    ("159819.SZ", "人工智能ETF"),
    ("159732.SZ", "消费电子ETF"),
    ("512170.SH", "医疗ETF"),
    ("518880.SH", "黄金ETF"),
    ("512400.SH", "有色ETF南方"),
    ("515220.SH", "煤炭ETF"),
]

# 港股（hk_daily）。该接口当前账户限 1 次/小时，所以一次请求全部代码。
HK_STOCKS = [
    ("00700.HK", "腾讯控股"),
    ("09988.HK", "阿里巴巴-W"),
    ("03690.HK", "美团-W"),
    ("00981.HK", "中芯国际"),
    ("03033.HK", "南方恒生科技"),
]

# 关注但不在 FUNDS 持仓里的基金（多为 QDII）
WATCH_FUNDS = [
    ("017731", "嘉实全球产业升级股票发起式C"),
    ("018147", "建信新兴市场混合C"),
    ("539002", "建信新兴市场混合A"),
    ("018036", "长城全球新能源车股票发起式C"),
    ("006373", "国富全球科技互联混合人民币A"),
]

# 科技资金流（moneyflow_ind_dc，东财行业/概念板块，金额单位元）
FLOW_SECTORS = ["半导体", "通信设备", "消费电子", "元件", "光学光电子"]
FLOW_TECH_INDUSTRIES = ["半导体", "通信设备", "消费电子", "元件", "光学光电子", "电子化学品", "其他电子",
                        "计算机设备", "软件开发", "IT服务", "通信服务", "自动化设备", "游戏"]
FLOW_TECH_CONCEPT_KEYS = ["芯片", "半导体", "存储", "光刻", "人工智能", "AI", "算力", "CPO", "服务器", "机器人",
                          "消费电子", "先进封装", "液冷", "数据中心", "PCB", "国产软件", "信创"]
FLOW_DAYS = 10

# 研报：只留与持仓主题相关的行业，或持仓穿透个股
REPORT_INDUSTRIES = ["半导体", "元件", "其他电子", "电子化学品", "光学光电子", "消费电子", "通信设备", "计算机设备",
                     "软件开发", "IT服务", "自动化设备", "化学制药", "生物制品", "医疗器械", "医疗服务"]
REPORT_DAYS = 3
REPORT_LIMIT = 30
ANNS_DAYS = 5

# 快讯（news）来源，按顺序尝试，取到即止
NEWS_SOURCES = [s for s in os.environ.get("TUSHARE_NEWS_SRC", "cls,sina").split(",") if s]
NEWS_LIMIT = 40


class TushareError(Exception):
    pass


def call(token, api_name, params=None, fields=""):
    body = json.dumps({
        "api_name": api_name,
        "token": token,
        "params": params or {},
        "fields": fields,
    }).encode("utf-8")
    req = urllib.request.Request(API_URL, data=body, headers={"Content-Type": "application/json"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    else:
        raise TushareError(f"{api_name} 请求失败：{last}")
    if payload.get("code") != 0:
        raise TushareError(f"{api_name}：{payload.get('msg') or payload.get('code')}")
    data = payload.get("data") or {}
    fields_out = data.get("fields") or []
    time.sleep(0.25)
    return [dict(zip(fields_out, row)) for row in data.get("items") or []]


def ymd(d):
    return d.strftime("%Y%m%d")


def fmt_date(s):
    s = str(s or "")
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 else s


def num(v, nd=None):
    try:
        v = None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None
    return round(v, nd) if (v is not None and nd is not None) else v


def section(fn, name=""):
    """Run one dataset; return its data or an error marker."""
    t0 = time.time()
    try:
        out = {"ok": True, **fn()}
    except (TushareError, WebError) as exc:
        out = {"ok": False, "error": str(exc)}
    except Exception as exc:  # keep other sections alive
        out = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    print(f"{name} 用时 {time.time() - t0:.0f} 秒", file=sys.stderr, flush=True)
    return out


def by_date_desc(rows, key="trade_date"):
    return sorted(rows, key=lambda r: str(r.get(key) or ""), reverse=True)


def bar(code, name, r, pct_key="pct_chg"):
    close, pre = num(r.get("close")), num(r.get("pre_close"))
    change = num(r.get("change"))
    if change is None and close is not None and pre:
        change = close - pre
    pct = num(r.get(pct_key))
    if pct is None and close is not None and pre:
        pct = (close / pre - 1) * 100
    return {
        "code": code, "name": name, "date": fmt_date(r.get("trade_date")),
        "open": num(r.get("open")), "high": num(r.get("high")), "low": num(r.get("low")),
        "close": close, "pre_close": pre,
        "change": None if change is None else round(change, 4),
        "pct": None if pct is None else round(pct, 4),
    }


# ---------- datasets ----------

def fetch_cn_indices(token, start, end):
    items, dates = [], set()
    for code, name in CN_INDICES:
        rows = by_date_desc(call(token, "index_daily", {"ts_code": code, "start_date": start, "end_date": end},
                                 "ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg"))
        if code == "000001.SH":
            dates.update(r["trade_date"] for r in rows)
        items.append(bar(code, name, rows[0]) if rows else {"code": code, "name": name, "missing": True})

    # 两市成交（daily_info：SH_MARKET + SZ_MARKET，单位亿元）
    turnover, turnover_error = [], None
    try:
        for d in sorted(dates, reverse=True)[:5]:
            rows = call(token, "daily_info", {"trade_date": d}, "trade_date,ts_code,amount")
            amt = {r["ts_code"]: num(r.get("amount")) for r in rows}
            if amt.get("SH_MARKET") is not None and amt.get("SZ_MARKET") is not None:
                turnover.append({"date": fmt_date(d), "sh": round(amt["SH_MARKET"], 2), "sz": round(amt["SZ_MARKET"], 2),
                                 "total": round(amt["SH_MARKET"] + amt["SZ_MARKET"], 2)})
    except TushareError as exc:
        turnover_error = str(exc)
    return {"items": items, "turnover": turnover, "turnover_error": turnover_error,
            "trade_dates": sorted(dates)}


def fetch_global(token, start, end):
    items = []
    for code, name, region in GLOBAL_INDICES:
        rows = by_date_desc(call(token, "index_global", {"ts_code": code, "start_date": start, "end_date": end},
                                 "ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg"))
        it = bar(code, name, rows[0]) if rows else {"code": code, "name": name, "missing": True}
        it["region"] = region
        items.append(it)
    return {"items": items}


def fetch_us_stocks(token, start, end):
    items = []
    for code, name in US_STOCKS:
        rows = by_date_desc(call(token, "us_daily", {"ts_code": code, "start_date": start, "end_date": end},
                                 "ts_code,trade_date,open,high,low,close,pre_close,pct_change"))
        items.append(bar(code, name, rows[0], "pct_change") if rows else {"code": code, "name": name, "missing": True})
    return {"items": items}


def fetch_etfs(token, start, end):
    items = []
    for code, name in ETFS:
        rows = by_date_desc(call(token, "fund_daily", {"ts_code": code, "start_date": start, "end_date": end},
                                 "ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg,amount"))
        it = bar(code, name, rows[0]) if rows else {"code": code, "name": name, "missing": True}
        it["short"] = code.split(".")[0]
        items.append(it)
    return {"items": items}


def fetch_hk(token, hk_dates):
    """港股个股。hk_daily 每小时只能调用 1 次，所以按交易日一次取全市场，再挑出关注的代码。"""
    if not hk_dates:
        raise TushareError("港股交易日没有取到")
    rows = call(token, "hk_daily", {"trade_date": hk_dates[0]},
                "ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg")
    by_code = {r.get("ts_code"): r for r in rows}
    items = []
    for code, name in HK_STOCKS:
        r = by_code.get(code)
        items.append(bar(code, name, r) if r else {"code": code, "name": name, "missing": True})
    if all(it.get("missing") for it in items):
        raise TushareError(f"hk_daily 在 {hk_dates[0]} 没有返回这些代码的数据")
    return {"items": items}


def fetch_hk_any(token, hk_dates):
    """港股个股：先用 tushare，超过每天 5 次的限额或没取到时改用腾讯行情。"""
    try:
        out = fetch_hk(token, hk_dates)
        out["source"] = "tushare"
        return out
    except TushareError as exc:
        tushare_error = str(exc)
    out = web_sources.hk_quotes(HK_STOCKS)
    out["source"] = "腾讯行情"
    out["tushare_error"] = tushare_error
    return out


def fetch_fx(token, start, end):
    """人民币汇率：中间价来自中国外汇交易中心，离岸人民币来自 tushare fx_daily。"""
    out, errors = {}, []
    try:
        out["fixing"] = web_sources.cny_fixing()
    except (WebError, ValueError) as exc:
        errors.append(f"中间价：{exc}")
    try:
        rows = by_date_desc(call(token, "fx_daily", {"ts_code": "USDCNH.FXCM", "start_date": start, "end_date": end},
                                 "ts_code,trade_date,bid_close,ask_close"))
        series = []
        for r in rows[:6]:
            b, a = num(r.get("bid_close")), num(r.get("ask_close"))
            if b and a:
                series.append({"date": fmt_date(r["trade_date"]), "close": round((b + a) / 2, 4)})
        if series:
            out["cnh"] = series
        else:
            errors.append("离岸人民币：fx_daily 没有数据")
    except TushareError as exc:
        errors.append(f"离岸人民币：{exc}")
    if not out:
        raise WebError("；".join(errors))
    out["errors"] = errors
    return out


def fetch_hsgt(token, start, end):
    """北向资金。交易所 2024 年 8 月起不再公布北向每日净买入，这里给的是沪股通、深股通的成交额。"""
    rows = by_date_desc(call(token, "moneyflow_hsgt", {"start_date": start, "end_date": end},
                             "trade_date,hgt,sgt,north_money"))
    items = []
    for r in rows[:10]:
        h, z = num(r.get("hgt")), num(r.get("sgt"))
        if h is None or z is None:
            continue
        # 单位：百万元 → 亿元
        items.append({"date": fmt_date(r["trade_date"]), "hgt": round(h / 100, 2), "sgt": round(z / 100, 2),
                      "total": round((h + z) / 100, 2)})
    if not items:
        raise TushareError("moneyflow_hsgt 没有返回数据")
    return {"items": items}


def read_index_html():
    with open(INDEX_HTML, encoding="utf-8") as fh:
        return fh.read()


def holding_funds():
    """Fund codes and names from the FUNDS list in index.html, so the NAV
    table follows the holdings without a second list to maintain."""
    m = re.search(r"var FUNDS=\[(.*?)\n\s*\];", read_index_html(), re.S)
    funds, seen = [], set()
    for line in (m.group(1) if m else "").splitlines():
        g = re.search(r"g:'([^']*)'", line)
        n = re.search(r"n:'([^']*)'", line)
        c = re.search(r"c:'(\d{6})'", line)
        if not (n and c) or (g and g.group(1) == "redeem") or c.group(1) in seen:
            continue
        seen.add(c.group(1))
        funds.append((c.group(1), n.group(1), "holding"))
    for code, name in WATCH_FUNDS:
        if code not in seen:
            seen.add(code)
            funds.append((code, name, "watch"))
    return funds


def fetch_fund_nav(token, start, end):
    items = []
    for code, name, group in holding_funds():
        rows = call(token, "fund_nav", {"ts_code": f"{code}.OF", "start_date": start, "end_date": end},
                    "ts_code,ann_date,nav_date,unit_nav,accum_nav,adj_nav")
        uniq = {}
        for r in rows:  # 同一净值日可能有多行（更正），按净值日去重
            uniq.setdefault(str(r.get("nav_date")), r)
        rows = [uniq[k] for k in sorted(uniq, reverse=True)][:2]
        if not rows:
            items.append({"code": code, "name": name, "group": group, "missing": True})
            continue
        cur = rows[0]
        pct = prev_date = None
        if len(rows) > 1:
            prev_date = fmt_date(rows[1].get("nav_date"))
            a, b = num(cur.get("adj_nav")), num(rows[1].get("adj_nav"))
            if not (a and b):
                a, b = num(cur.get("unit_nav")), num(rows[1].get("unit_nav"))
            if a and b:
                pct = round((a / b - 1) * 100, 2)
        items.append({"code": code, "name": name, "group": group, "date": fmt_date(cur.get("nav_date")),
                      "prev_date": prev_date, "nav": num(cur.get("unit_nav")), "pct": pct})
    return {"items": items}


def fetch_techflow(token, trade_dates):
    days = sorted(trade_dates)[-FLOW_DAYS:]
    if not days:
        raise TushareError("没有可用的交易日")
    series = {name: [] for name in FLOW_SECTORS}
    latest_rows = []
    for d in days:
        rows = call(token, "moneyflow_ind_dc", {"trade_date": d})
        if rows:
            latest_rows, latest_day = rows, d
        ind = {r["name"]: r for r in rows if r.get("content_type") == "行业"}
        for name in FLOW_SECTORS:
            r = ind.get(name)
            if not r:
                continue
            yi = lambda k: round((num(r.get(k)) or 0) / 1e8, 2)
            series[name].append({
                "date": f"{int(d[4:6])}/{int(d[6:8])}", "trade_date": d,
                "main": yi("net_amount"), "net_yi": yi("net_amount"),
                "elg": yi("buy_elg_amount"), "lg": yi("buy_lg_amount"),
                "md": yi("buy_md_amount"), "sm": yi("buy_sm_amount"),
                "pct": num(r.get("pct_change"), 2), "lead": r.get("buy_sm_amount_stock") or "",
            })
    if not latest_rows:
        raise TushareError("moneyflow_ind_dc 没有返回数据")

    def snap(r):
        return {"name": r["name"], "net_yi": round((num(r.get("net_amount")) or 0) / 1e8, 2),
                "pct": num(r.get("pct_change"), 2), "lead": r.get("buy_sm_amount_stock") or ""}

    net = lambda r: num(r.get("net_amount")) or 0
    ind_sorted = sorted([r for r in latest_rows if r.get("content_type") == "行业"], key=net, reverse=True)
    con_sorted = sorted([r for r in latest_rows if r.get("content_type") == "概念"], key=net, reverse=True)
    tech_ind = [snap(r) for r in ind_sorted if any(k in r["name"] for k in FLOW_TECH_INDUSTRIES)]
    tech_con = [snap(r) for r in con_sorted if any(k in r["name"] for k in FLOW_TECH_CONCEPT_KEYS)]
    if len(tech_con) > 20:  # 概念太多时取流入前 10 和流出前 10
        tech_con = tech_con[:10] + tech_con[-10:]
    return {
        "as_of": fmt_date(latest_day), "window": [fmt_date(days[0]), fmt_date(days[-1])],
        "sectors": {k: {"series": v} for k, v in series.items() if v},
        "industry_tech": tech_ind,
        "concept_tech": tech_con,
        "industry_top10": [snap(r) for r in ind_sorted[:10]],
        "industry_bottom10": [snap(r) for r in ind_sorted[-10:][::-1]],
    }


def fetch_margin(token, start, end):
    rows = call(token, "margin", {"start_date": start, "end_date": end}, "trade_date,exchange_id,rzye,rzrqye")
    by_d = {}
    for r in rows:
        x = by_d.setdefault(r["trade_date"], {"rzye": 0.0, "rzrqye": 0.0, "n": 0})
        x["rzye"] += num(r.get("rzye")) or 0
        x["rzrqye"] += num(r.get("rzrqye")) or 0
        x["n"] += 1
    full = max((v["n"] for v in by_d.values()), default=0)
    out = [{"date": fmt_date(d), "rzye_yi": round(v["rzye"] / 1e8, 2), "rzrqye_yi": round(v["rzrqye"] / 1e8, 2)}
           for d, v in sorted(by_d.items(), reverse=True) if v["n"] == full]
    return {"items": out[:5]}


def penetration_a_codes():
    """A-share stocks listed in the page's 持仓穿透 table."""
    m = re.search(r"持仓穿透(.*?)</table>", read_index_html(), re.S)
    out = {}
    for name, code in re.findall(r"<tr><td>([^<]+)</td><td>(\d{6})</td>", m.group(1) if m else ""):
        out[code + (".SH" if code.startswith(("6", "5", "9")) else ".SZ")] = name
    return out


def clean_report_title(t, inst=""):
    t = re.sub(r"\.pdf$", "", str(t or ""))
    t = re.sub(r"_\d{8}$", "", t)
    if inst and t.startswith(inst + "_"):  # 有的标题前面带「机构名_」
        t = t[len(inst) + 1:]
    return t


def fetch_reports(token, trade_dates):
    if not trade_dates:
        raise TushareError("A 股交易日没有取到")
    stocks = penetration_a_codes()
    items = []
    for d in sorted(trade_dates, reverse=True)[:REPORT_DAYS]:
        rows = call(token, "research_report", {"trade_date": d},
                    "trade_date,title,report_type,author,name,ts_code,inst_csname,ind_name,url")
        for r in rows:
            ind = str(r.get("ind_name") or "")
            hit_stock = r.get("ts_code") in stocks
            if not hit_stock and not any(k in ind for k in REPORT_INDUSTRIES):
                continue
            url = str(r.get("url") or "")
            items.append({
                "date": fmt_date(r.get("trade_date")), "title": clean_report_title(r.get("title"), r.get("inst_csname") or ""),
                "type": r.get("report_type") or "", "inst": r.get("inst_csname") or "",
                "ind": ind if ind != "None" else "", "stock": r.get("name") or "", "holding": bool(hit_stock),
                "url": url if url.startswith("https://") else "",
            })
    seen, uniq = set(), []
    for it in sorted(items, key=lambda x: x["date"], reverse=True):  # 同一篇研报可能在多天重复出现
        key = (it["title"], it["inst"])
        if key not in seen:
            seen.add(key)
            uniq.append(it)
    items = sorted(uniq, key=lambda x: not x["holding"])  # 持仓穿透个股的研报排前面（排序稳定，日期仍新到旧）
    return {"items": items[:REPORT_LIMIT], "days": REPORT_DAYS, "industries": REPORT_INDUSTRIES}


def fetch_anns(token, trade_dates):
    if not trade_dates:
        raise TushareError("A 股交易日没有取到")
    stocks = penetration_a_codes()
    items = []
    for d in sorted(trade_dates, reverse=True)[:ANNS_DAYS]:
        rows = call(token, "anns_d", {"ann_date": d}, "ann_date,ts_code,name,title,url")
        for r in rows:
            if r.get("ts_code") in stocks:
                url = str(r.get("url") or "")
                items.append({"date": fmt_date(r.get("ann_date")), "code": r["ts_code"],
                              "name": r.get("name") or stocks[r["ts_code"]], "title": r.get("title") or "",
                              "url": url if url.startswith("https://") else ""})
    items.sort(key=lambda x: x["date"], reverse=True)
    return {"items": items[:40], "stocks": list(stocks.values()), "days": ANNS_DAYS}


def fetch_news(token, now):
    start = (now - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    end = now.strftime("%Y-%m-%d %H:%M:%S")
    errors = []
    for src in NEWS_SOURCES:
        try:
            rows = call(token, "news", {"src": src, "start_date": start, "end_date": end},
                        "datetime,title,content,channels")
        except TushareError as exc:
            errors.append(str(exc))
            continue
        rows = sorted(rows, key=lambda r: str(r.get("datetime") or ""), reverse=True)
        items = []
        for r in rows[:NEWS_LIMIT]:
            content = re.sub(r"\s+", " ", str(r.get("content") or "")).strip()
            title = str(r.get("title") or "").strip()
            items.append({"time": str(r.get("datetime") or ""), "title": title, "content": content[:300]})
        return {"src": src, "items": items}
    raise TushareError("；".join(errors) or "news 没有可用来源")


def load_previous():
    if not os.path.exists(OUT_FILE):
        return {}
    try:
        txt = open(OUT_FILE, encoding="utf-8").read()
        return json.loads(txt[txt.index("{"): txt.rindex("}") + 1])
    except Exception:
        return {}


def main():
    token = os.environ.get("TUSHARE_TOKEN", "").strip()
    if not token:
        print("TUSHARE_TOKEN 没有设置，跳过。", file=sys.stderr)
        return 2

    now = datetime.now(BJT)
    end = ymd(now)
    start = ymd(now - timedelta(days=21))
    start_fund = ymd(now - timedelta(days=30))

    data = {"generated_at": now.strftime("%Y-%m-%d %H:%M"), "timezone": "Asia/Shanghai", "source": "tushare"}
    data["cn_indices"] = section(lambda: fetch_cn_indices(token, start, end), "cn_indices")
    trade_dates = data["cn_indices"].get("trade_dates") or []
    data["global_indices"] = section(lambda: fetch_global(token, start, end), "global_indices")
    data["us_stocks"] = section(lambda: fetch_us_stocks(token, start, end), "us_stocks")
    data["etfs"] = section(lambda: fetch_etfs(token, start, end), "etfs")
    hsi = [it for it in (data["global_indices"].get("items") or []) if it.get("code") == "HSI" and it.get("date")]
    hk_dates = [hsi[0]["date"].replace("-", "")] if hsi else sorted(trade_dates, reverse=True)[:1]
    data["hk_stocks"] = section(lambda: fetch_hk_any(token, hk_dates), "hk_stocks")
    data["us_extra"] = section(web_sources.us_extra, "us_extra")
    data["fx"] = section(lambda: fetch_fx(token, start, end), "fx")
    data["hsgt"] = section(lambda: fetch_hsgt(token, start, end), "hsgt")
    data["fund_nav"] = section(lambda: fetch_fund_nav(token, start_fund, end), "fund_nav")
    data["techflow"] = section(lambda: fetch_techflow(token, trade_dates), "techflow")
    data["margin"] = section(lambda: fetch_margin(token, start, end), "margin")
    data["reports"] = section(lambda: fetch_reports(token, trade_dates), "reports")
    data["anns"] = section(lambda: fetch_anns(token, trade_dates), "anns")
    data["news"] = section(lambda: fetch_news(token, now), "news")

    # 某个分区这次失败、上次成功时，沿用上次的数据并标明
    previous = load_previous()
    for k, v in list(data.items()):
        if isinstance(v, dict) and v.get("ok") is False:
            old = previous.get(k)
            if isinstance(old, dict) and old.get("ok"):
                kept = dict(old)
                kept["stale"] = True
                kept["stale_error"] = v["error"]
                kept["stale_since"] = old.get("stale_since") or previous.get("generated_at")
                data[k] = kept

    sections = [k for k, v in data.items() if isinstance(v, dict) and "ok" in v]
    for k in sections:
        v = data[k]
        if v.get("stale"):
            status = "沿用上次 - " + v["stale_error"]
        else:
            status = "ok" if v["ok"] else "失败 - " + v["error"]
        print(f"{k}: {status}")
    if not any(data[k]["ok"] and not data[k].get("stale") for k in sections):
        print("所有接口都失败，不写文件。", file=sys.stderr)
        return 1

    js = ("// 由 scripts/fetch_tushare.py 自动生成，请勿手改。数据源：tushare。\n"
          "window.TUSHARE_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n")
    with open(OUT_FILE, "w", encoding="utf-8") as fh:
        fh.write(js)
    print(f"已写入 {os.path.relpath(OUT_FILE, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
