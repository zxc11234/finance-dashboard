import json, os, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
TOKEN = os.environ["TUSHARE_TOKEN"]
now = datetime.now(timezone(timedelta(hours=8)))
E = now.strftime("%Y%m%d"); S = (now - timedelta(days=10)).strftime("%Y%m%d"); D1 = (now - timedelta(days=1)).strftime("%Y%m%d")
def call(api, params, fields=""):
    body = json.dumps({"api_name": api, "token": TOKEN, "params": params, "fields": fields}).encode()
    req = urllib.request.Request("https://api.tushare.pro", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())
P = [
 ("index_daily", {"ts_code": "000001.SH", "start_date": S, "end_date": E}),
 ("index_global", {"ts_code": "SPX", "start_date": S, "end_date": E}),
 ("index_global", {"ts_code": "SOX", "start_date": S, "end_date": E}),
 ("index_global", {"ts_code": "NDX", "start_date": S, "end_date": E}),
 ("index_global", {"ts_code": "VIX", "start_date": S, "end_date": E}),
 ("index_global", {"ts_code": "XIN9", "start_date": S, "end_date": E}),
 ("fund_nav", {"ts_code": "017731.OF", "start_date": S, "end_date": E}),
 ("fund_daily", {"ts_code": "512480.SH", "start_date": S, "end_date": E}),
 ("us_daily", {"ts_code": "NVDA", "start_date": S, "end_date": E}),
 ("us_daily", {"ts_code": "SMH", "start_date": S, "end_date": E}),
 ("hk_daily", {"ts_code": "00700.HK", "start_date": S, "end_date": E}),
 ("daily", {"ts_code": "688012.SH", "start_date": S, "end_date": E}),
 ("daily_info", {"trade_date": D1}),
 ("moneyflow_ind_dc", {"trade_date": D1}),
 ("moneyflow_ind_ths", {"trade_date": D1}),
 ("moneyflow_hsgt", {"start_date": S, "end_date": E}),
 ("margin", {"start_date": S, "end_date": E}),
 ("index_dailybasic", {"trade_date": D1}),
 ("news", {"src": "cls", "start_date": (now - timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S"), "end_date": now.strftime("%Y-%m-%d %H:%M:%S")}),
 ("major_news", {"start_date": (now - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S"), "end_date": now.strftime("%Y-%m-%d %H:%M:%S")}),
 ("cctv_news", {"date": D1}),
 ("anns_d", {"ann_date": D1}),
 ("research_report", {"start_date": S, "end_date": E}),
 ("fund_portfolio", {"ts_code": "017811.OF"}),
 ("shibor", {"start_date": S, "end_date": E}),
 ("fx_daily", {"ts_code": "USDCNH.FXCM", "start_date": S, "end_date": E}),
 ("cn_cpi", {"start_m": "202601", "end_m": "202612"}),
]
for api, params in P:
    tag = api + ("(" + params.get("ts_code", "") + ")" if "ts_code" in params else "")
    try:
        r = call(api, params)
    except Exception as e:
        print(f"PROBE {tag}: NETERR {e}"); continue
    if r.get("code") != 0:
        print(f"PROBE {tag}: ERR {r.get('code')} {r.get('msg')}")
    else:
        d = r.get("data") or {}; items = d.get("items") or []; f = d.get("fields") or []
        dk = next((k for k in ("trade_date","nav_date","date","datetime","pub_time","ann_date","end_date","month") if k in f), None)
        latest = max((str(x[f.index(dk)]) for x in items), default="") if dk else ""
        print(f"PROBE {tag}: OK rows={len(items)} latest={latest} fields={','.join(f[:12])}")
    time.sleep(0.4)
