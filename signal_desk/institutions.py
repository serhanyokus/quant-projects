"""What large holders did with a stock: quarterly 13F changes (Yahoo) and today's ARK fund holdings. Usage: python institutions.py GEV MCHP"""
import sys, io, time, urllib.request, pandas as pd, yfinance as yf
ARK = {"ARKK": "ARK_INNOVATION_ETF_ARKK", "ARKQ": "ARK_AUTONOMOUS_TECH._&_ROBOTICS_ETF_ARKQ", "ARKW": "ARK_NEXT_GENERATION_INTERNET_ETF_ARKW", "ARKF": "ARK_BLOCKCHAIN_&_FINTECH_INNOVATION_ETF_ARKF", "ARKG": "ARK_GENOMIC_REVOLUTION_ETF_ARKG", "ARKX": "ARK_SPACE_EXPLORATION_&_INNOVATION_ETF_ARKX"}
def ark():
    out = []
    for f, n in ARK.items():
        try: out.append(pd.read_csv(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f"https://assets.ark-funds.com/fund-documents/funds-etf-csv/{n}_HOLDINGS.csv", headers={"User-Agent": "research-script/1.0"}), timeout=20).read())))
        except Exception as e: print("ARK file missing:", f, type(e).__name__)
    d = pd.concat(out).dropna(subset=["ticker"]); d["w"] = d["weight (%)"].astype(str).str.rstrip("%").astype(float); return d
def show(tickers):
    a = ark(); print("ARK date", a.date.max(), "| funds read:", a.fund.nunique())
    for t in tickers:
        h = None
        for k in range(4):
            try: h = yf.Ticker(t).institutional_holders
            except Exception: pass
            if h is not None and len(h): break
            time.sleep(4)
        if h is None or h.empty: print(t, "no 13F data"); continue
        h = h.head(10); c = h.pctChange.astype(float); net = (h.Shares * c / (1 + c)).sum() / (h.Shares / (1 + c)).sum(); x = a[a.ticker == t]
        print(f"{t}: top 10 holders changed their combined stake by {net:+.1%} (as of {h['Date Reported'].max().date()}); {int((c > .001).sum())} bought, {int((c < -.001).sum())} sold. Biggest move: {h.loc[c.abs().idxmax(), 'Holder']} {c[c.abs().idxmax()]:+.0%}. ARK: " + (", ".join(f"{r.fund} {r.w}%" for r in x.itertuples()) or "none"))
if __name__ == "__main__": show([s.upper() for s in sys.argv[1:]])
