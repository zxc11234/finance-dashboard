import json, os, time, urllib.request, urllib.error, ssl, csv, io
from datetime import datetime, timedelta, timezone
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36", "Accept": "*/*"}
def get(url, headers=None, timeout=20):
    h = dict(UA); h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200]
    except Exception as e:
        return None, str(e).encode()
def show(name, url, headers=None, parse=None):
    t = time.time(); st, b = get(url, headers)
    out = b.decode("utf-8", "replace")
    try:
        if parse and st == 200: out = parse(b)
    except Exception as e: out = "PARSE ERR %s :: %s" % (e, b[:200])
    print("SRC", name, st, "%.1fs" % (time.time()-t), str(out)[:400].replace("\n"," | "))
def yparse(b):
    j = json.loads(b)["chart"]["result"][0]
    ts = j["timestamp"]; c = j["indicators"]["quote"][0]["close"]
    m = j["meta"]
    return [m.get("symbol"), m.get("exchangeTimezoneName"), m.get("regularMarketPrice"), m.get("chartPreviousClose")] + [(datetime.fromtimestamp(a, timezone.utc).strftime("%m-%d %H:%M"), x) for a, x in list(zip(ts, c))[-4:]]
for host in ("query1", "query2"):
    for s in ("%5ESOX", "%5EVIX", "%5ENDX", "SMH", "SOXX"):
        show("yahoo-"+host+"-"+s, "https://%s.finance.yahoo.com/v8/finance/chart/%s?range=1mo&interval=1d" % (host, s), parse=yparse)
for s in ("^ndx", "^sox", "^vix", "smh.us", "soxx.us", "^spx"):
    show("stooq-"+s, "https://stooq.com/q/d/l/?s=%s&i=d" % s, parse=lambda b: b.decode()[-200:])
show("cboe-vix", "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv", parse=lambda b: b.decode()[-120:])
show("sina", "https://hq.sinajs.cn/list=gb_smh,gb_soxx,gb_$ndx,gb_$sox,gb_$vix,gb_ndx,gb_sox", {"Referer": "https://finance.sina.com.cn"}, parse=lambda b: b.decode("gbk","replace"))
for s, ac in (("SOX","index"),("NDX","index"),("SMH","etf")):
    show("nasdaq-"+s, "https://api.nasdaq.com/api/quote/%s/historical?assetclass=%s&fromdate=2026-12-01&limit=5" % (s, ac), {"Accept":"application/json","Origin":"https://www.nasdaq.com","Referer":"https://www.nasdaq.com/"})
show("tencent", "https://qt.gtimg.cn/q=usSMH,usSOXX,us.NDX,us.SOX,us.VIX", parse=lambda b: b.decode("gbk","replace"))
show("tencent-kline", "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=us.SOX,day,,,5,qfq")
show("chinamoney-ccpr", "https://www.chinamoney.com.cn/r/cms/www/chinamoney/data/fx/ccpr.json")
TOKEN = os.environ.get("TUSHARE_TOKEN")
if TOKEN:
    def call(api, params, fields=""):
        body = json.dumps({"api_name": api, "token": TOKEN, "params": params, "fields": fields}).encode()
        req = urllib.request.Request("https://api.tushare.pro", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r: j = json.loads(r.read())
        if j.get("code") != 0: return None, j.get("msg")
        d = j["data"]; return [dict(zip(d["fields"], x)) for x in d["items"]], d["fields"]
    for api, p in (("moneyflow_hsgt", {"start_date": "20261201", "end_date": "20261216"}),
                   ("fx_daily", {"ts_code": "USDCNH.FXCM", "start_date": "20261205", "end_date": "20261216"}),
                   ("fx_daily", {"ts_code": "USDCNY.FXCM", "start_date": "20261205", "end_date": "20261216"}),
                   ("hsgt_top10", {"trade_date": "20261215", "market_type": "1"}),
                   ("ggt_daily", {"start_date": "20261201", "end_date": "20261216"}),
                   ("cn_m", {"start_m": "202609", "end_m": "202612"}),
                   ("shibor", {"start_date": "20261210", "end_date": "20261216"})):
        try:
            r, f = call(api, p)
            print("TS", api, p.get("ts_code",""), f if r is None else (len(r), r[:3]))
        except Exception as e: print("TS", api, "EXC", e)
        time.sleep(0.4)
