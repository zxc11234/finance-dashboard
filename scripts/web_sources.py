"""公开网站上的补充行情，给 tushare 没有的品种用。

- 费城半导体指数、纳斯达克100：纳斯达克官网的历史行情接口，不行再用新浪美股行情
- VIX：芝加哥期权交易所（Cboe）官网公布的每日历史数据
- SMH、SOXX、KWEB：纳斯达克官网，不行再用腾讯行情
- 港股个股：腾讯行情（tushare 的 hk_daily 每天只能调 5 次，超了才用这里）
- 人民币汇率中间价：中国外汇交易中心（chinamoney.com.cn）

只用 Python 标准库。每个品种单独取，某个来源失败就换下一个。
"""
import csv
import io
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
NASDAQ_HEADERS = {"Accept": "application/json", "Origin": "https://www.nasdaq.com",
                  "Referer": "https://www.nasdaq.com/"}
SINA_HEADERS = {"Referer": "https://finance.sina.com.cn"}
BJT = timezone(timedelta(hours=8))
HKT = BJT

# code, 名称, 纳斯达克代码, 纳斯达克资产类别, 新浪代码, 腾讯代码
US_EXTRA = [
    ("SOX", "费城半导体", "SOX", "index", "gb_$sox", None),
    ("NDX", "纳斯达克100", "NDX", "index", "gb_$ndx", "usNDX"),
    ("VIX", "VIX 恐慌指数", None, None, None, None),
    ("SMH", "半导体ETF SMH", "SMH", "etf", "gb_smh", "usSMH"),
    ("SOXX", "费城半导体ETF SOXX", "SOXX", "etf", "gb_soxx", "usSOXX"),
    ("KWEB", "中概互联网ETF KWEB", "KWEB", "etf", "gb_kweb", "usKWEB"),
]


class WebError(Exception):
    pass


def get(url, headers=None, timeout=20, tries=2):
    h = {"User-Agent": UA, "Accept": "*/*"}
    h.update(headers or {})
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = exc
            time.sleep(2 * (i + 1))
    raise WebError(f"{url.split('/')[2]} 没有响应：{last}")


def fnum(s):
    try:
        return float(str(s).replace(",", "").replace("$", "").strip())
    except (TypeError, ValueError):
        return None


def mk(code, name, date, close, pre, src, extra=None):
    if close is None:
        raise WebError("没有收盘价")
    it = {"code": code, "name": name, "date": date, "close": round(close, 4),
          "pre_close": None if pre is None else round(pre, 4), "src": src}
    if pre:
        it["change"] = round(close - pre, 4)
        it["pct"] = round((close / pre - 1) * 100, 4)
    if extra:
        it.update(extra)
    return it


def from_nasdaq(code, name, sym, asset):
    since = (datetime.now(BJT) - timedelta(days=20)).strftime("%Y-%m-%d")
    url = f"https://api.nasdaq.com/api/quote/{sym}/historical?assetclass={asset}&fromdate={since}&limit=10"
    j = json.loads(get(url, NASDAQ_HEADERS))
    rows = (((j.get("data") or {}).get("tradesTable") or {}).get("rows")) or []
    rows = [r for r in rows if fnum(r.get("close")) is not None]
    if not rows:
        raise WebError("纳斯达克官网没有返回数据")
    rows.sort(key=lambda r: datetime.strptime(r["date"], "%m/%d/%Y"), reverse=True)
    d = datetime.strptime(rows[0]["date"], "%m/%d/%Y").strftime("%Y-%m-%d")
    pre = fnum(rows[1]["close"]) if len(rows) > 1 else None
    return mk(code, name, d, fnum(rows[0]["close"]), pre, "纳斯达克官网",
              {"open": fnum(rows[0].get("open")), "high": fnum(rows[0].get("high")), "low": fnum(rows[0].get("low"))})


def from_sina(code, name, sym):
    raw = get(f"https://hq.sinajs.cn/list={sym}", SINA_HEADERS).decode("gbk", "replace")
    body = raw.split('"')[1] if raw.count('"') >= 2 else ""
    f = body.split(",")
    if len(f) < 27 or fnum(f[1]) is None:
        raise WebError("新浪没有返回数据")
    # f[25] 形如 "Dec 15 05:15PM EST"，是美东时间
    try:
        d = datetime.strptime(f[25].rsplit(" ", 2)[0] + " " + str(f[29] if len(f) > 29 else datetime.now().year),
                              "%b %d %Y").strftime("%Y-%m-%d")
    except (ValueError, IndexError):
        raise WebError("新浪的日期看不懂")
    return mk(code, name, d, fnum(f[1]), fnum(f[26]), "新浪财经")


def tencent_fields(codes):
    raw = get("https://qt.gtimg.cn/q=" + ",".join(codes)).decode("gbk", "replace")
    out = {}
    for line in raw.split(";"):
        if "=" not in line or '"' not in line:
            continue
        key = line.split("=")[0].strip().replace("v_", "")
        f = line.split('"')[1].split("~")
        if len(f) > 32:
            out[key] = f
    return out


def from_tencent_us(code, name, sym):
    f = tencent_fields([sym]).get(sym)
    if not f or fnum(f[3]) is None:
        raise WebError("腾讯没有返回数据")
    # f[30] 形如 "2026-12-15 16:00:01"，是美东时间
    return mk(code, name, f[30][:10], fnum(f[3]), fnum(f[4]), "腾讯行情")


def vix_from_cboe():
    raw = get("https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv").decode("utf-8", "replace")
    rows = [r for r in csv.reader(io.StringIO(raw)) if r and r[0][:1].isdigit()]
    if len(rows) < 2:
        raise WebError("Cboe 没有返回数据")
    last, prev = rows[-1], rows[-2]
    d = datetime.strptime(last[0], "%m/%d/%Y").strftime("%Y-%m-%d")
    return mk("VIX", "VIX 恐慌指数", d, fnum(last[4]), fnum(prev[4]), "Cboe 官网",
              {"open": fnum(last[1]), "high": fnum(last[2]), "low": fnum(last[3])})


def us_extra():
    """费城半导体、纳指100、VIX、SMH、SOXX、KWEB 的最近收盘。"""
    items, errors = [], []
    for code, name, nsym, asset, sina, tq in US_EXTRA:
        tries = []
        if code == "VIX":
            tries.append(vix_from_cboe)
        if nsym:
            tries.append(lambda c=code, n=name, s=nsym, a=asset: from_nasdaq(c, n, s, a))
        if tq:
            tries.append(lambda c=code, n=name, s=tq: from_tencent_us(c, n, s))
        if sina:
            tries.append(lambda c=code, n=name, s=sina: from_sina(c, n, s))
        got, errs = [], []
        for fn in tries:
            try:
                got.append(fn())
            except (WebError, ValueError, KeyError, IndexError) as exc:
                errs.append(str(exc))
            if got and (code != "NDX" or len(got) >= 2):
                break
        if got:
            # 纳斯达克官网的纳指100 有时晚一天更新，两个来源里取日期新的
            items.append(max(got, key=lambda x: x["date"]))
        else:
            items.append({"code": code, "name": name, "missing": True, "error": "；".join(errs)})
            errors.append(f"{name}：{errs[-1] if errs else '没有来源'}")
        time.sleep(0.5)
    if all(it.get("missing") for it in items):
        raise WebError("；".join(errors))
    return {"items": items, "errors": errors}


def hk_quotes(stocks):
    """港股个股报价（腾讯行情）。stocks: [(\"00700.HK\", \"腾讯控股\"), ...]"""
    keys = ["hk" + c.split(".")[0] for c, _ in stocks]
    fields = tencent_fields(keys)
    now = datetime.now(HKT)
    items = []
    for (code, name), k in zip(stocks, keys):
        f = fields.get(k)
        if not f or fnum(f[3]) is None:
            items.append({"code": code, "name": name, "missing": True})
            continue
        try:
            ts = datetime.strptime(f[30], "%Y/%m/%d %H:%M:%S").replace(tzinfo=HKT)
        except ValueError:
            items.append({"code": code, "name": name, "missing": True})
            continue
        closed = ts.date() < now.date() or ts.hour >= 16
        it = mk(code, name, ts.strftime("%Y-%m-%d"), fnum(f[3]), fnum(f[4]), "腾讯行情",
                {"high": fnum(f[33]), "low": fnum(f[34]), "time": ts.strftime("%H:%M"), "closed": closed})
        items.append(it)
    if all(it.get("missing") for it in items):
        raise WebError("腾讯行情没有返回港股数据")
    return {"items": items}


def cny_fixing():
    """人民币汇率中间价（中国外汇交易中心，每个工作日 9:15 公布）。"""
    j = json.loads(get("https://www.chinamoney.com.cn/r/cms/www/chinamoney/data/fx/ccpr.json"))
    data = j.get("data") or {}
    want = {"USD/CNY": "美元/人民币", "EUR/CNY": "欧元/人民币", "100JPY/CNY": "100日元/人民币", "HKD/CNY": "港元/人民币"}
    out = []
    for r in j.get("records") or []:
        if r.get("vrtEName") in want and fnum(r.get("price")) is not None:
            out.append({"pair": r["vrtEName"], "name": want[r["vrtEName"]], "price": fnum(r["price"]),
                        "bp": fnum(r.get("bpDouble"))})
    if not out:
        raise WebError("中国外汇交易中心没有返回中间价")
    try:
        d = datetime.strptime(data.get("lastDateEn", ""), "%d/%m/%Y %H:%M").strftime("%Y-%m-%d %H:%M")
    except ValueError:
        d = ""
    out.sort(key=lambda x: list(want).index(x["pair"]))
    return {"date": d, "items": out}
