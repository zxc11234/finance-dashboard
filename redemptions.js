/* 现金 / 赎回在途（C1）。全部已到账的记录只作历史；到账后的钱在余额宝里，不重复计入现金。 */
window.REDEMPTIONS = {
  "asOf": "2026-12-17",
  "note": "全部赎回已到账：11-04 六笔 11 月到账；嘉实、建信 12-08 两笔用户 12-17 确认到账，金额含在支付宝 12-17 总金额 1,799,459.19 里，不另计。",
  "cashTargetPct": 0.12,
  "redemptions": [
    {
      "date": "2026-11-04",
      "account": "支付宝",
      "code": "017811",
      "name": "东方人工智能主题混合C",
      "shares": 129294.89,
      "navRefDate": "2026-11-03",
      "navRef": 2.0023,
      "amountEst": 258887,
      "status": "已到账",
      "expectedArrive": "2026-11-05",
      "arriveNote": "11 月已到账，算在之后的余额宝里"
    },
    {
      "date": "2026-11-04",
      "account": "支付宝",
      "code": "006503",
      "name": "财通集成电路产业股票C",
      "shares": 62492.56,
      "navRefDate": "2026-11-03",
      "navRef": 3.6473,
      "amountEst": 227929,
      "status": "已到账",
      "expectedArrive": "2026-11-05",
      "arriveNote": "11 月已到账，算在之后的余额宝里"
    },
    {
      "date": "2026-11-04",
      "account": "支付宝",
      "code": "005661",
      "name": "嘉实资源精选股票C",
      "shares": 63325.31,
      "navRefDate": "2026-11-03",
      "navRef": 4.0121,
      "amountEst": 254067,
      "status": "已到账",
      "expectedArrive": "2026-11-05",
      "arriveNote": "11 月已到账，算在之后的余额宝里"
    },
    {
      "date": "2026-11-04",
      "account": "支付宝",
      "code": "008619",
      "name": "永赢医药健康C",
      "shares": 37189.24,
      "navRefDate": "2026-11-03",
      "navRef": 1.0976,
      "amountEst": 40819,
      "status": "已到账",
      "expectedArrive": "2026-11-05",
      "arriveNote": "11 月已到账，算在之后的余额宝里"
    },
    {
      "date": "2026-11-04",
      "account": "支付宝",
      "code": "019671",
      "name": "广发港股创新药ETF联接(QDII)C",
      "shares": 16781.34,
      "navRefDate": "2026-11-03",
      "navRef": 1.1869,
      "amountEst": 19918,
      "status": "已到账",
      "expectedArrive": "2026-11-06",
      "arriveNote": "11 月已到账，算在之后的余额宝里"
    },
    {
      "date": "2026-11-04",
      "account": "支付宝",
      "code": "003231",
      "name": "创金合信医疗保健行业股票C",
      "shares": 10236.84,
      "navRefDate": "2026-11-03",
      "navRef": 1.5091,
      "amountEst": 15448,
      "status": "已到账",
      "expectedArrive": "2026-11-05",
      "arriveNote": "11 月已到账，算在之后的余额宝里"
    },
    {
      "date": "2026-12-08",
      "account": "嘉实",
      "code": "017731",
      "name": "嘉实全球产业升级股票发起式C",
      "shares": 55450.5,
      "status": "已到账",
      "arriveNote": "含在支付宝 12-17 总金额里（用户 12-17 确认）"
    },
    {
      "date": "2026-12-08",
      "account": "建信",
      "code": "018147",
      "name": "建信新兴市场混合C",
      "shares": 98777.69,
      "status": "已到账",
      "arriveNote": "含在支付宝 12-17 总金额里（用户 12-17 确认）"
    }
  ],
  "amountEstTotal": 817068,
  "ops": {
    "doNotRebuyIcAiToday": true,
    "qdiiDefaultHold": true,
    "remainingFocus": [
      "018036",
      "006373",
      "539002",
      "017731",
      "018147"
    ]
  }
};
