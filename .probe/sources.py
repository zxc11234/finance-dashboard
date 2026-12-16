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
LIM=400
def show(name, url, headers=None, parse=None):
    t = time.time(); st, b = get(url, headers)
    out = b.decode("utf-8", "replace")
    try:
        if parse and st == 200: out = parse(b)
    except Exception as e: out = "PARSE ERR %s :: %s" % (e, b[:200])
    print("SRC", name, st, "%.1fs" % (time.time()-t), str(out)[:LIM].replace("\n"," | "))
def yparse(b):
    j = json.loads(b)["chart"]["result"][0]
    ts = j["timestamp"]; c = j["indicators"]["quote"][0]["close"]
    m = j["meta"]
    return [m.get("symbol"), m.get("exchangeTimezoneName"), m.get("regularMarketPrice"), m.get("chartPreviousClose")] + [(datetime.fromtimestamp(a, timezone.utc).strftime("%m-%d %H:%M"), x) for a, x in list(zip(ts, c))[-4:]]
LIM=3000
show("tencent", "https://qt.gtimg.cn/q=usNDX,us.NDX,usIXIC,us.IXIC,usSOX,us.SOX,usVIX,us.VIX,usSMH,usSOXX,hk00700,hk09988,hkHSI", parse=lambda b: b.decode("gbk","replace"))
show("sina", "https://hq.sinajs.cn/list=gb_$ndx,gb_$sox,gb_$vix,gb_ixic,gb_$ixic,rt_hk00700,hkHSI", {"Referer": "https://finance.sina.com.cn"}, parse=lambda b: b.decode("gbk","replace"))
show("chinamoney-ccpr", "https://www.chinamoney.com.cn/r/cms/www/chinamoney/data/fx/ccpr.json")
LIM=900
for s_, ac in (("NDX","index"),("SOX","index"),("VIX","index"),("SOXX","etf")):
    show("nasdaq-"+s_, "https://api.nasdaq.com/api/quote/%s/historical?assetclass=%s&fromdate=2026-12-08&limit=5" % (s_, ac), {"Accept":"application/json","Origin":"https://www.nasdaq.com","Referer":"https://www.nasdaq.com/"})
    show("nasdaq-info-"+s_, "https://api.nasdaq.com/api/quote/%s/info?assetclass=%s" % (s_, ac), {"Accept":"application/json","Origin":"https://www.nasdaq.com","Referer":"https://www.nasdaq.com/"})
