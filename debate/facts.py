"""Facts for one US company from SEC filings (XBRL), plus price, technicals, macro and headlines from Yahoo Finance."""
import json, os, urllib.request
import numpy as np, pandas as pd, yfinance as yf

# The SEC asks automated users to identify themselves: set SEC_USER_AGENT to "name contact".
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "research-script/1.0")}
CIK = {"VRT": 1674101, "AAPL": 320193, "MSFT": 789019, "NVDA": 1045810, "AMD": 2488, "BA": 12927, "SNOW": 1640147, "SHOP": 1594805, "MCK": 927653, "CAH": 721371}
FLOW = {"revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"], "operating_income": ["OperatingIncomeLoss"], "net_income": ["NetIncomeLoss"],
        "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"], "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]}
STOCK = {"receivables": ["AccountsReceivableNetCurrent"], "inventory": ["InventoryNet"], "customer_prepayments": ["ContractWithCustomerLiabilityCurrent"],
         "long_term_debt": ["LongTermDebtNoncurrent", "LongTermDebt"], "cash": ["CashAndCashEquivalentsAtCarryingValue"], "equity": ["StockholdersEquity"]}

def _get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30))
def cik(t):
    if t in CIK: return CIK[t]
    for r in _get("https://www.sec.gov/files/company_tickers.json").values():
        if r["ticker"] == t: return r["cik_str"]
    raise ValueError(f"{t}: no SEC number found")

def _rows(g, tags):
    best = pd.DataFrame()
    for t in tags:
        if t in g:
            d = pd.DataFrame(next(iter(g[t]["units"].values())))
            d = d[d.form.isin(["10-K", "10-Q"])]
            if len(d) and (best.empty or d.end.max() > best.end.max()): best = d
    return best.sort_values("filed") if len(best) else best

def facts(ticker):
    t = ticker.upper(); j = _get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik(t):010d}.json"); g = j["facts"]["us-gaap"]
    out, src = {}, {}
    def put(k, v, s): 
        if v is not None and np.isfinite(v): out[k] = float(v); src[k] = s
    for k, tags in FLOW.items():
        d = _rows(g, tags)
        if d.empty or "start" not in d: continue
        d = d.assign(days=(pd.to_datetime(d.end) - pd.to_datetime(d.start)).dt.days).drop_duplicates(["start", "end"], keep="last")
        end = d.end.max(); y = d[d.end == end].sort_values("days").iloc[-1]                          # year to date
        pe = str(int(end[:4]) - 1) + end[4:]; p = d[(d.end.str[:7] == pe[:7]) & ((d.days - y.days).abs() < 12)]
        fy = d[(d.days > 350) & (d.end < y.end)].sort_values("end")
        s = f"SEC {y.form} filed {y.filed}"
        put(f"{k}_ytd_musd", y.val / 1e6, s); src[f"{k}_ytd_musd"] += f", {y.start} to {end}"
        if len(p): put(f"{k}_ytd_prior_musd", p.val.iloc[-1] / 1e6, s); put(f"{k}_ytd_growth_pct", (y.val / p.val.iloc[-1] - 1) * 100, "computed")
        if y.days > 350: put(f"{k}_ttm_musd", y.val / 1e6, s)
        elif len(p) and len(fy): put(f"{k}_ttm_musd", (fy.val.iloc[-1] + y.val - p.val.iloc[-1]) / 1e6, "computed: last year + this year to date - prior year to date")
        q = d[(d.days > 80) & (d.days < 100)].sort_values("end"); q = q if len(q) and q.end.iloc[-1] == end else q.iloc[:0]
        if len(q):
            put(f"{k}_quarter_musd", q.val.iloc[-1] / 1e6, s); e = q.end.iloc[-1]; qp = q[q.end.str[:7] == str(int(e[:4]) - 1) + e[4:7]]
            if len(qp): put(f"{k}_quarter_growth_pct", (q.val.iloc[-1] / qp.val.iloc[-1] - 1) * 100, "computed")
    for k, tags in STOCK.items():
        d = _rows(g, tags)
        if d.empty: continue
        d = d.drop_duplicates("end", keep="last").sort_values("end"); l = d.iloc[-1]; ye = d[d.end == str(int(l.end[:4]) - 1) + "-12-31"]
        put(f"{k}_musd", l.val / 1e6, f"SEC {l.form} filed {l.filed}, at {l.end}")
        if len(ye): put(f"{k}_year_end_musd", ye.val.iloc[-1] / 1e6, "SEC, prior year end"); put(f"{k}_change_ytd_musd", (l.val - ye.val.iloc[-1]) / 1e6, "computed"); put(f"{k}_change_ytd_pct", (l.val / ye.val.iloc[-1] - 1) * 100, "computed")
    G = out.get
    if G("revenue_ttm_musd"): put("operating_margin_ttm_pct", G("operating_income_ttm_musd", np.nan) / G("revenue_ttm_musd") * 100, "computed")
    if G("revenue_quarter_musd"): put("operating_margin_quarter_pct", G("operating_income_quarter_musd", np.nan) / G("revenue_quarter_musd") * 100, "computed")
    put("free_cash_flow_ytd_musd", G("operating_cash_flow_ytd_musd", np.nan) - G("capex_ytd_musd", np.nan), "computed")
    if G("operating_cash_flow_ytd_musd"): put("prepayments_share_of_ytd_cash_flow_pct", G("customer_prepayments_change_ytd_musd", np.nan) / G("operating_cash_flow_ytd_musd") * 100, "computed: rise in customer prepayments / operating cash flow")
    y = yf.Ticker(t); i = y.info; h = y.history(period="2y"); c = h.Close; px = c.iloc[-1]; day = str(c.index[-1].date()); Y = f"Yahoo Finance, {day}"
    put("price_usd", px, Y); put("market_cap_musd", i.get("marketCap", np.nan) / 1e6, Y); put("forward_pe", i.get("forwardPE", np.nan), Y); put("trailing_pe", i.get("trailingPE", np.nan), Y); put("analyst_target_usd", i.get("targetMeanPrice", np.nan), Y)
    if not G("market_cap_musd"):
        d = _rows(g, ["WeightedAverageNumberOfDilutedSharesOutstanding"]); put("market_cap_musd", px * d.sort_values("end").val.iloc[-1] / 1e6, "computed: price x diluted shares")
    net = G("long_term_debt_musd", 0) - G("cash_musd", 0); put("net_debt_musd", net, "computed: long-term debt - cash")
    if G("operating_income_ttm_musd"): put("ev_to_operating_income", (G("market_cap_musd") + net) / G("operating_income_ttm_musd"), "computed")
    if G("operating_cash_flow_ttm_musd"): put("fcf_yield_pct", (G("operating_cash_flow_ttm_musd") - G("capex_ttm_musd", 0)) / G("market_cap_musd") * 100, "computed")
    put("ma50_usd", c.tail(50).mean(), Y); put("ma200_usd", c.tail(200).mean(), Y); put("high_52w_usd", h.High.tail(252).max(), Y); put("low_52w_usd", h.Low.tail(252).min(), Y)
    put("below_52w_high_pct", (px / h.High.tail(252).max() - 1) * 100, "computed"); r = c.pct_change().dropna(); put("volatility_1y_pct", r.tail(252).std() * 252 ** .5 * 100, "computed")
    put("return_1y_pct", (px / c.iloc[-253] - 1) * 100 if len(c) > 253 else np.nan, "computed"); put("max_drawdown_1y_pct", (c.tail(252) / c.tail(252).cummax() - 1).min() * 100, "computed")
    m = yf.download(["^TNX", "SPY", "^VIX"], period="2y", progress=False)["Close"].ffill(); put("us_10y_yield_pct", m["^TNX"].iloc[-1], Y); put("us_10y_change_3m_pp", m["^TNX"].iloc[-1] - m["^TNX"].iloc[-64], "computed"); put("vix", m["^VIX"].iloc[-1], Y)
    a = pd.concat([r.tz_localize(None).rename("x"), m.SPY.pct_change().rename("m")], axis=1, sort=True).sort_index().dropna().tail(252); put("beta_1y", a.x.cov(a.m) / a.m.var(), "computed against SPY")
    news = [(n.get("content", {}).get("title"), (n.get("content", {}).get("pubDate") or "")[:10]) for n in (y.news or [])][:8]
    return {"ticker": t, "name": j["entityName"], "date": day, "facts": {k: round(v, 2) for k, v in out.items()}, "sources": src, "headlines": [n for n in news if n[0]]}

if __name__ == "__main__":
    import sys; r = facts(sys.argv[1] if len(sys.argv) > 1 else "VRT"); print(json.dumps(r, indent=1))
