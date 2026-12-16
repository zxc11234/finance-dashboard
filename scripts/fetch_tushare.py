#!/usr/bin/env python3
"""Pull market data from tushare and write tushare-data.js for the dashboard.

The token is read from the TUSHARE_TOKEN environment variable (a GitHub
Actions secret in CI). It is never written to any file.

Each dataset is fetched on its own. If one interface fails (for example the
account lacks the points or permission for it), that section records the
error message and the others are still written, so the page can say exactly
what is missing instead of going blank.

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
# 两市成交 = 上证综指成交额 + 深证综指成交额（两者覆盖各自交易所全部股票）
TURNOVER_INDICES = [("000001.SH", "沪市"), ("399106.SZ", "深市")]

# 境外指数（index_global）
GLOBAL_INDICES = [
    ("N225", "日经225"),
    ("KS11", "韩国综指"),
    ("HSI", "恒生指数"),
    ("HKTECH", "恒生科技"),
    ("DJI", "道琼斯"),
    ("SPX", "标普500"),
    ("IXIC", "纳斯达克"),
]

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
            with urllib.request.urlopen(req, timeout=30) as resp:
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
    return [dict(zip(fields_out, row)) for row in data.get("items") or []]


def ymd(d):
    return d.strftime("%Y%m%d")


def fmt_date(s):
    s = str(s or "")
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 else s


def num(v):
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def section(fn):
    """Run one dataset; return its data or an error marker."""
    try:
        return {"ok": True, **fn()}
    except TushareError as exc:
        return {"ok": False, "error": str(exc)}
    except Exception as exc:  # keep other sections alive
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def latest_rows(rows, date_key="trade_date", n=2):
    rows = sorted(rows, key=lambda r: str(r.get(date_key) or ""), reverse=True)
    return rows[:n]


def fetch_cn_indices(token, start, end):
    items = []
    for code, name in CN_INDICES:
        rows = latest_rows(call(token, "index_daily", {"ts_code": code, "start_date": start, "end_date": end},
                                "ts_code,trade_date,close,pre_close,change,pct_chg,amount"))
        if not rows:
            items.append({"code": code, "name": name, "missing": True})
            continue
        r = rows[0]
        items.append({
            "code": code, "name": name, "date": fmt_date(r["trade_date"]),
            "close": num(r.get("close")), "change": num(r.get("change")), "pct": num(r.get("pct_chg")),
        })
        time.sleep(0.2)

    # 两市成交：按交易日对齐，金额单位千元 → 亿元
    by_date = {}
    for code, label in TURNOVER_INDICES:
        rows = call(token, "index_daily", {"ts_code": code, "start_date": start, "end_date": end},
                    "ts_code,trade_date,amount")
        for r in rows:
            amt = num(r.get("amount"))
            if amt is None:
                continue
            by_date.setdefault(r["trade_date"], {})[label] = amt / 1e5
        time.sleep(0.2)
    turnover = []
    for d in sorted(by_date, reverse=True):
        parts = by_date[d]
        if len(parts) == len(TURNOVER_INDICES):
            turnover.append({"date": fmt_date(d), "sh": round(parts["沪市"], 2), "sz": round(parts["深市"], 2),
                             "total": round(parts["沪市"] + parts["深市"], 2)})
    return {"items": items, "turnover": turnover[:5]}


def fetch_global(token, start, end):
    items = []
    for code, name in GLOBAL_INDICES:
        rows = latest_rows(call(token, "index_global", {"ts_code": code, "start_date": start, "end_date": end},
                                "ts_code,trade_date,close,pre_close,change,pct_chg"))
        if not rows:
            items.append({"code": code, "name": name, "missing": True})
            continue
        r = rows[0]
        items.append({
            "code": code, "name": name, "date": fmt_date(r["trade_date"]),
            "close": num(r.get("close")), "change": num(r.get("change")), "pct": num(r.get("pct_chg")),
        })
        time.sleep(0.2)
    return {"items": items}


def holding_funds():
    """Read fund codes and names from the FUNDS list in index.html, so the
    NAV table follows the holdings without a second list to maintain."""
    with open(INDEX_HTML, encoding="utf-8") as fh:
        html = fh.read()
    m = re.search(r"var FUNDS=\[(.*?)\n\s*\];", html, re.S)
    if not m:
        return []
    funds, seen = [], set()
    for line in m.group(1).splitlines():
        g = re.search(r"g:'([^']*)'", line)
        n = re.search(r"n:'([^']*)'", line)
        c = re.search(r"c:'(\d{6})'", line)
        if not (n and c) or (g and g.group(1) == "redeem") or c.group(1) in seen:
            continue
        seen.add(c.group(1))
        funds.append((c.group(1), n.group(1)))
    return funds


def fetch_fund_nav(token, start, end):
    items = []
    for code, name in holding_funds():
        rows = call(token, "fund_nav", {"ts_code": f"{code}.OF", "start_date": start, "end_date": end},
                    "ts_code,ann_date,nav_date,unit_nav,accum_nav,adj_nav")
        rows = latest_rows(rows, "nav_date", 2)
        if not rows:
            items.append({"code": code, "name": name, "missing": True})
            continue
        cur = rows[0]
        pct = None
        if len(rows) > 1:
            a, b = num(cur.get("adj_nav")), num(rows[1].get("adj_nav"))
            if not (a and b):
                a, b = num(cur.get("unit_nav")), num(rows[1].get("unit_nav"))
            if a and b:
                pct = round((a / b - 1) * 100, 2)
        items.append({"code": code, "name": name, "date": fmt_date(cur.get("nav_date")),
                      "nav": num(cur.get("unit_nav")), "pct": pct})
        time.sleep(0.3)
    return {"items": items}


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
            items.append({"time": str(r.get("datetime") or ""), "title": title,
                          "content": content[:300]})
        return {"src": src, "items": items}
    raise TushareError("；".join(errors) or "news 没有可用来源")


def main():
    token = os.environ.get("TUSHARE_TOKEN", "").strip()
    if not token:
        print("TUSHARE_TOKEN 没有设置，跳过。", file=sys.stderr)
        return 2

    now = datetime.now(BJT)
    end = ymd(now)
    start_short = ymd(now - timedelta(days=20))
    start_fund = ymd(now - timedelta(days=30))

    data = {
        "generated_at": now.strftime("%Y-%m-%d %H:%M"),
        "timezone": "Asia/Shanghai",
        "source": "tushare",
        "cn_indices": section(lambda: fetch_cn_indices(token, start_short, end)),
        "global_indices": section(lambda: fetch_global(token, start_short, end)),
        "fund_nav": section(lambda: fetch_fund_nav(token, start_fund, end)),
        "news": section(lambda: fetch_news(token, now)),
    }

    ok = [k for k, v in data.items() if isinstance(v, dict) and v.get("ok")]
    for k, v in data.items():
        if isinstance(v, dict) and "ok" in v:
            print(f"{k}: {'ok' if v['ok'] else '失败 - ' + v['error']}")
    if not ok:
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
