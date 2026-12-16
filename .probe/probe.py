import json, os, time, urllib.request
from datetime import datetime, timedelta, timezone
TOKEN = os.environ["TUSHARE_TOKEN"]
now = datetime.now(timezone(timedelta(hours=8)))
E = now.strftime("%Y%m%d"); S = (now - timedelta(days=10)).strftime("%Y%m%d"); D1 = "20261215"
def call(api, params, fields=""):
    body = json.dumps({"api_name": api, "token": TOKEN, "params": params, "fields": fields}).encode()
    req = urllib.request.Request("https://api.tushare.pro", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read())
    if j.get("code") != 0: return None, j.get("msg")
    d = j["data"]; return [dict(zip(d["fields"], x)) for x in d["items"]], d["fields"]
r, f = call("moneyflow_ind_dc", {"trade_date": D1})
print("MF fields", f)
print("MF content_types", sorted(set(x["content_type"] for x in r)))
for x in r:
    if x["name"] in ("半导体","通信设备","消费电子","元件","光学光电子"): print("MF", json.dumps(x, ensure_ascii=False))
print("MF sample", json.dumps(r[0], ensure_ascii=False))
r, f = call("research_report", {"trade_date": D1}); print("RR fields", f); print("RR ind", sorted(set(str(x.get("ind_name")) for x in r))[:80]); print("RR types", sorted(set(str(x.get("report_type")) for x in r)))
for x in r[:3]: print("RR", json.dumps(x, ensure_ascii=False)[:400])
for c in ["MU","GOOGL","AMD","TSM","AVGO","KWEB","SOXX","QQQ"]:
    rr, ff = call("us_daily", {"ts_code": c, "start_date": S, "end_date": E}); print("US", c, (len(rr) if rr is not None else ff), rr and max(x["trade_date"] for x in rr))
    time.sleep(0.3)
for c in ["09988.HK","03690.HK","00981.HK","03033.HK"]:
    rr, ff = call("hk_daily", {"ts_code": c, "start_date": S, "end_date": E}); print("HK", c, (len(rr) if rr is not None else ff))
for c in ["018036.OF","006373.OF","539002.OF","018147.OF","006503.OF"]:
    rr, ff = call("fund_nav", {"ts_code": c, "start_date": S, "end_date": E}); print("NAV", c, rr and sorted((x["nav_date"],x["unit_nav"],x["adj_nav"]) for x in rr)[-3:])
rr, ff = call("major_news", {"start_date": (now - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S"), "end_date": now.strftime("%Y-%m-%d %H:%M:%S")}, "title,pub_time,src")
print("MN srcs", sorted(set(x["src"] for x in rr)))
rr, ff = call("daily_info", {"trade_date": D1}); print("DI", [(x["ts_code"], x["ts_name"], x["amount"]) for x in rr])
rr, ff = call("margin", {"trade_date": D1}); print("MG", rr)
rr, ff = call("moneyflow_hsgt", {"trade_date": D1}); print("HSGT", rr)
