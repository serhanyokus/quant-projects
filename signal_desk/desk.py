"""Signal Desk: insider and House trade signals -> proposal -> human approval -> paper order.

No broker connection and no real orders. The code only suggests; nothing is bought until you run `approve`.

  python desk.py collect             download insider and House data (about 5 minutes)
  python desk.py backtest            test the insider signal on past data
  python desk.py propose             list new ideas you do not already hold
  python desk.py approve 1 3         queue paper orders (filled at the next open)
  python desk.py reject 2            drop an idea
  python desk.py export             write ../desk.json for the public page
  python desk.py update              fill orders, check stops and time exits, print the account
"""
import sys, re, json, io, os, time, zipfile, subprocess, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np, pandas as pd, yfinance as yf

START_CASH = 100_000.0
COST = 0.001          # each way
RISK = 0.01           # share of the account lost if the stop is hit
CAP = 0.10            # largest position
MAX_POS = 8
HOLD = 63             # trading days
MIN_BUY = 100_000     # smallest insider purchase that counts, USD
LOOKBACK = 30         # calendar days of signals used
MIN_SCORE = 3
UA = {"User-Agent": "research-script/1.0"}
HOUSE = "https://disclosures-clerk.house.gov/public_disc"
D = "data/"; STATE = "account.json"; IDEAS = "proposals.csv"

def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()

# ---------- 1. collect ----------
def collect():
    os.makedirs(D + "ptr", exist_ok=True)
    open(D + "sp500.csv", "wb").write(get("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"))
    syms = [s.replace(".", "-") for s in pd.read_csv(D + "sp500.csv").Symbol]
    def one(s):
        for k in range(3):
            try:
                x = yf.Ticker(s).insider_transactions
                return None if x is None or x.empty else x.assign(ticker=s)
            except Exception: time.sleep(2 * (k + 1))
    with ThreadPoolExecutor(6) as p: r = [x for x in p.map(one, syms) if x is not None]
    pd.concat(r).to_pickle(D + "insider.pkl")
    print("insider data for", len(r), "of", len(syms), "companies")
    collect_house()

ROW = re.compile(r"\(([A-Z.]{1,6})\)\s*\[ST\].{0,80}?\b(P|S|S \(partial\)|E)\s+(\d\d/\d\d/\d{4})\s*(\d\d/\d\d/\d{4})\s*\$([\d,]+)(?:\s*-\s*\$([\d,]+))?", re.S)
def collect_house(days=90):
    os.makedirs(D + "ptr", exist_ok=True)
    now = pd.Timestamp.today(); parts = []
    for y in sorted({(now - pd.Timedelta(days=days)).year, now.year}):      # the window can span two years
        try: z = zipfile.ZipFile(io.BytesIO(get(f"{HOUSE}/financial-pdfs/{y}FD.zip")))
        except (OSError, zipfile.BadZipFile) as err: print(f"no House list for {y}:", err); continue
        parts.append(pd.read_csv(io.BytesIO(z.read(f"{y}FD.txt")), sep="\t").assign(year=y))
    if not parts: raise SystemExit("House data unavailable")
    t = pd.concat(parts); t["filed"] = pd.to_datetime(t.FilingDate)
    t = t[(t.FilingType == "P") & (t.filed >= pd.Timestamp.today() - pd.Timedelta(days=days))]
    rows, read = [], 0
    for r in t.itertuples():
        f = f"{D}ptr/{r.DocID}.pdf"
        try:
            if not os.path.exists(f): open(f, "wb").write(get(f"{HOUSE}/ptr-pdfs/{r.year}/{r.DocID}.pdf")); time.sleep(.3)
            x = subprocess.run(["pdftotext", "-raw", f, "-"], capture_output=True, text=True).stdout
        except (OSError, ValueError) as err: print("skipped", r.DocID, err); continue
        read += len(x.strip()) > 200
        for m in ROW.finditer(x):
            rows.append(dict(ticker=m[1].replace(".", "-"), side=m[2][0], traded=pd.to_datetime(m[3]), filed=r.filed, low=int(m[5].replace(",", "")), high=int((m[6] or "0").replace(",", "")), doc=r.DocID, year=r.year, member=re.sub(r"\b(Mr|Mrs|Ms|Dr)\.? ", "", f"{r.First} {r.Last}")))
    h = pd.DataFrame(rows); h.to_pickle(D + "house.pkl")
    json.dump(dict(reports=len(t), readable=read), open(D + "house_meta.json", "w"))
    print(f"House: {len(t)} reports, {read} readable (the rest are scans), {len(h)} stock trades")

# ---------- 2. signals ----------
def insider_buys():
    d = pd.read_pickle(D + "insider.pkl"); d = d[d.Text.str.startswith("Purchase", na=False)].copy()
    d["date"] = pd.to_datetime(d["Start Date"]); d["top"] = d.Position.str.contains("Chief Executive|Chief Financial|CEO|CFO|President", case=False, na=False)
    g = d.groupby(["ticker", "date", "Insider"]).agg(value=("Value", "sum"), top=("top", "max")).reset_index()
    return g[g.value >= MIN_BUY]

def prices(t, start):
    x = yf.download(sorted(set(t) | {"SPY"}), start=start, auto_adjust=True, progress=False)
    return x["Open"], x["High"], x["Low"], x["Close"]

def score(asof=None):
    asof = asof or pd.Timestamp.today().normalize(); a = asof - pd.Timedelta(days=LOOKBACK)
    b = insider_buys(); b = b[(b.date > a) & (b.date <= asof)]
    s = b.groupby("ticker").agg(insiders=("Insider", "nunique"), usd=("value", "sum"), top=("top", "max"), last=("date", "max"))
    h = pd.read_pickle(D + "house.pkl"); lag = (h.filed - h.traded).dt.days
    h = h[(h.filed > a) & (h.filed <= asof) & (lag >= 0) & (lag <= 60)]   # drop typos and trades reported very late
    s = s.join(h[h.side == "P"].groupby("ticker").member.nunique().rename("house_buy"), how="outer").join(h[h.side == "S"].groupby("ticker").member.nunique().rename("house_sell"), how="left")
    s[["insiders", "usd", "house_buy", "house_sell"]] = s[["insiders", "usd", "house_buy", "house_sell"]].fillna(0); s["top"] = s.top.eq(True)
    s["score"] = 2 * (s.insiders > 0) + (s.insiders >= 2) + s.top + (s.house_buy > s.house_sell)
    return s

# ---------- 3. proposals ----------
def load():
    return json.load(open(STATE)) if os.path.exists(STATE) else dict(cash=START_CASH, pos={}, orders=[], log=[], start=str(pd.Timestamp.today().date()))
def save(a):
    json.dump(a, open(STATE + ".tmp", "w"), indent=1); os.replace(STATE + ".tmp", STATE)

def propose():
    if os.path.exists(IDEAS): os.remove(IDEAS)          # old ideas expire
    a = load(); s = score(); held = set(a["pos"]) | {o["ticker"] for o in a["orders"]}
    s = s[(s.score >= MIN_SCORE) & ~s.index.isin(held)]
    if s.empty: print("no new ideas"); return
    O, H, L, C = prices(list(s.index) + list(a["pos"]), pd.Timestamp.today() - pd.Timedelta(days=420))
    tr = np.maximum(H - L, np.maximum((H - C.shift()).abs(), (L - C.shift()).abs())); atr = tr.rolling(20).mean().iloc[-1]
    s = s[s.index.isin(C.columns)]; s["price"] = C.iloc[-1]; s["trend"] = np.where(C.iloc[-1].reindex(s.index) > C.rolling(200).mean().iloc[-1].reindex(s.index), "up", "down")
    miss = s[s.trend == "down"]
    if len(miss): print("skipped, below the 200-day average:", ", ".join(miss.index))
    s = s[(s.trend == "up") & s.price.notna()].sort_values(["score", "usd"], ascending=False).head(MAX_POS)
    if s.empty: print("no new ideas in an uptrend"); return
    e = a["cash"] + sum(p["qty"] * C[t].iloc[-1] for t, p in a["pos"].items())
    s["stop"] = s.price - 2.5 * atr.reindex(s.index); s["qty"] = np.minimum(RISK * e / (s.price - s.stop), CAP * e / s.price).astype(int)
    s = s[s.qty > 0].reset_index().rename(columns={"index": "ticker"}); s.insert(0, "id", range(1, len(s) + 1)); s["asof"] = str(C.index[-1].date())
    s["last"] = s["last"].dt.date; s = s.round({"usd": 0, "price": 2, "stop": 2}); s.to_csv(IDEAS, index=False); print(s.to_string(index=False)); return s

def decide(ids, yes):
    if not os.path.exists(IDEAS): print("no ideas waiting; run propose first"); return
    p = pd.read_csv(IDEAS); a = load()
    for i in ids:
        q = p[p.id == i]
        if q.empty: print("no idea with id", i); continue
        r = q.iloc[0]
        if yes:
            if len(a["pos"]) + len(a["orders"]) >= MAX_POS: print("position limit reached"); break
            a["orders"].append(dict(ticker=str(r["ticker"]), qty=int(r.qty), risk=round(float(r.price - r.stop), 4), approved_after=str(pd.Timestamp.today().date()), score=int(r.score))); print("queued paper order:", r.ticker, int(r.qty))
        else: print("rejected:", r.ticker)
        p = p[p.id != i]
    p.to_csv(IDEAS, index=False); save(a)

# ---------- 4. paper account ----------
def update():
    a = load(); names = list(a["pos"]) + [o["ticker"] for o in a["orders"]]
    if not names: print("cash", round(a["cash"], 2), "- no positions or orders"); return
    O, H, L, C = prices(names, pd.Timestamp(a["start"]) - pd.Timedelta(days=10))
    for t in C.index[C.index > a.get("done", "1900")]:
        day = str(t.date())
        for o in list(a["orders"]):
            if day > o["approved_after"] and pd.notna(O.at[t, o["ticker"]]):
                px = float(O.at[t, o["ticker"]]); q = min(o["qty"], int(a["cash"] / (px * (1 + COST)))); a["orders"].remove(o)
                if q > 0: a["cash"] -= q * px * (1 + COST); a["pos"][o["ticker"]] = dict(qty=q, buy=px, date=day, stop=px - o["risk"], days=0)
        for s, p in list(a["pos"].items()):
            if day < p["date"] or pd.isna(C.at[t, s]): continue
            p["days"] += 1; out = None
            if L.at[t, s] <= p["stop"]: out = (min(float(O.at[t, s]), p["stop"]), "stop")
            elif p["days"] >= HOLD: out = (float(C.at[t, s]), "time")
            if out:
                a["cash"] += p["qty"] * out[0] * (1 - COST); del a["pos"][s]
                a["log"].append(dict(ticker=s, qty=p["qty"], buy=p["buy"], sell=out[0], opened=p["date"], closed=day, why=out[1], pnl=round(p["qty"] * (out[0] * (1 - COST) - p["buy"] * (1 + COST)), 2)))
        a["done"] = str(t)
    save(a); e = a["cash"] + sum(p["qty"] * float(C[s].dropna().iloc[-1]) for s, p in a["pos"].items())
    print(f"account {e:,.2f}  cash {a['cash']:,.2f}  open {len(a['pos'])}  waiting {len(a['orders'])}  closed {len(a['log'])}")
    for s, p in a["pos"].items(): print(f"  {s} {p['qty']} bought {p['buy']:.2f} now {float(C[s].dropna().iloc[-1]):.2f} stop {p['stop']:.2f}")

# ---------- 5. backtest ----------
def backtest():
    """Buy at the open three trading days after the trade date (insiders have two days to report)."""
    b = insider_buys(); O, H, L, C = prices(b.ticker, "2023-12-01"); ix = C.index; m = C.rolling(200).mean(); rows = []
    for (tk, dt), g in b.groupby(["ticker", "date"]):
        i = ix.searchsorted(dt)
        if tk not in C or i + 3 >= len(ix) or pd.isna(O[tk].iloc[i + 3]): continue
        w = b[(b.ticker == tk) & (b.date <= dt) & (b.date > dt - pd.Timedelta(days=LOOKBACK))]
        r = dict(ticker=tk, date=dt, two=w.Insider.nunique() >= 2, top=bool(w.top.any()), up=bool(C[tk].iloc[i + 2] > m[tk].iloc[i + 2]))
        for h in (21, 63):
            j = i + 3 + h
            r[h] = np.nan if j >= len(ix) else (C[tk].iloc[j] / O[tk].iloc[i + 3] - 1 - 2 * COST) - (C.SPY.iloc[j] / O.SPY.iloc[i + 3] - 1)
        rows.append(r)
    r = pd.DataFrame(rows).sort_values("date"); res = []
    def once(x):                                   # one trade per company per holding period
        keep, last = [], {}
        for q in x.itertuples():
            ok = q.ticker not in last or (q.date - last[q.ticker]).days > 91; keep.append(ok)
            if ok: last[q.ticker] = q.date
        return x[keep]
    for n, k in {"Any purchase over $100k": r.up | ~r.up, "Two or more insiders": r.two, "CEO, CFO or president": r.top, "Price above 200-day average": r.up, "Desk rule (score 3+, uptrend)": (r.two | r.top) & r.up}.items():
        for h in (21, 63):
            x = once(r[k]).dropna(subset=[h]); mo = x.groupby(x.date.dt.to_period("M"))[h].mean()
            res.append(dict(group=n, days=h, trades=len(x), mean=round(x[h].mean() * 100, 2), median=round(x[h].median() * 100, 2), beat_spy=round((x[h] > 0).mean() * 100), t_by_month=round(mo.mean() / (mo.std() / len(mo) ** .5), 2)))
    res = pd.DataFrame(res); res.to_csv("backtest.csv", index=False); print(res.to_string(index=False)); print(r.date.min().date(), r.date.max().date(), r.ticker.nunique(), "companies")

# ---------- 6. public page ----------
def export(days=60):
    """Public data only: insider purchases and House trades. The paper account is never exported."""
    sp = pd.read_csv(D + "sp500.csv"); name = dict(zip(sp.Symbol.str.replace(".", "-"), sp.Security)); raw = pd.read_pickle(D + "insider.pkl"); h = pd.read_pickle(D + "house.pkl")
    if raw.ticker.nunique() < 450 or len(h) < 50: raise SystemExit("too little data, keeping the old page")
    now = pd.Timestamp.today().normalize(); a = now - pd.Timedelta(days=days); d = lambda x: str(x.date())
    raw = raw[raw.Text.str.startswith("Purchase", na=False)].assign(date=lambda x: pd.to_datetime(x["Start Date"])); raw = raw[(raw.date > a) & (raw.date <= now)]
    g = raw.groupby(["date", "ticker", "Insider"]).agg(role=("Position", "first"), value=("Value", "sum"), shares=("Shares", "sum")).reset_index(); g = g[g.value >= 10_000].sort_values(["date", "value"], ascending=False)
    ins = [[d(r.date), r.ticker, name.get(r.ticker, ""), r.Insider.title(), str(r.role), int(r.value), int(r.shares)] for r in g.itertuples()]
    lag = (h.filed - h.traded).dt.days; w = h[(h.filed > a) & h.side.isin(["P", "S"])]; l = lag[w.index]; ok = w[(l >= 0) & (l <= 60)].sort_values(["filed", "traded"], ascending=False)
    hs = [[d(r.filed), d(r.traded), r.ticker, name.get(r.ticker, ""), r.member, r.side, r.low, r.high, f"{HOUSE}/ptr-pdfs/{r.year}/{r.doc}.pdf"] for r in ok.itertuples()]
    s = score(); s = s[s.score >= MIN_SCORE]; ideas = []
    if len(s):
        C = prices(s.index, now - pd.Timedelta(days=420))[3]; m = C.rolling(200).mean().iloc[-1]; c = C.iloc[-1]
        ideas = [[t, name.get(t, ""), int(r.score), int(r.insiders), int(r.usd), bool(r.top), int(r.house_buy), int(r.house_sell), round(float(c[t]), 2), round(float(m[t]), 2)] for t, r in s.sort_values(["score", "usd"], ascending=False).iterrows() if t in c and pd.notna(m[t])]
    out = dict(updated=d(now), days=days, insiders=ins, house=hs, late=int(len(w) - len(ok)), ideas=ideas, companies=int(pd.read_pickle(D + "insider.pkl").ticker.nunique()), **json.load(open(D + "house_meta.json")))
    json.dump(out, open("../desk.json", "w"), separators=(",", ":")); print("exported", len(ins), "insider purchases,", len(hs), "House trades,", out["late"], "left out,", len(ideas), "scored")

if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""; ids = [int(x) for x in sys.argv[2:]] if c in ("approve", "reject") else []
    f = {"collect": collect, "house": collect_house, "backtest": backtest, "propose": propose, "update": update, "export": export, "approve": lambda: decide(ids, True), "reject": lambda: decide(ids, False)}.get(c)
    f() if f else print(__doc__)
