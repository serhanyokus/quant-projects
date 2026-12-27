"""Does a tense voice in the Q&A say anything about the stock?

Rules fixed before looking at any return:
  stress = mean z-score of four Q&A-minus-prepared changes: pitch, pitch spread, pause share, filler words
  main test = Spearman correlation of stress with the 20-day return above SPY, starting at the close after the reaction day
  p-values from 4,000 shuffles; everything else is secondary and gets a Bonferroni limit
"""
import json, sys
import numpy as np, pandas as pd, yfinance as yf
from scipy.stats import spearmanr

T = {"Monro": "MNRO", "Culp": "CULP", "General Electric": "GE", "Danaher": "DHR", "Spire": "SR", "Ingersoll": "IR", "Constellium": "CSTM",
     "Travelers": "TRV", "Nextera": "NEE", "Fomento": "FMX", "Banco Santander": "SAN", "Mosaic": "MOS", "Nextar": "NXST", "Healthcare Realty": "HR",
     "Dentsply": "XRAY", "Aldeyra": "ALDX", "Affimed": "AFMD", "American Express": "AXP", "Illumina": "ILMN", "Conocophillips": "COP",
     "Pilgrims": "PPC", "One Gas": "OGS", "Adtran": "ADTN", "Eversource": "ES", "Sitime": "SITM", "Yeti": "YETI", "Hershey": "HSY",
     "Cumulus": "CMLS", "Clipper": "CLPR", "Indentiv": "INVE", "Pheonix": "FENG", "Lands End": "LE", "Innovative Solutions": "ISSC", "Rev Group": "REVG",
     "New Home": "NWHM", "Zagg": "ZAGG", "GCP": "GCP", "Earthstone": "ESTE", "AcelRX": "ACRX", "Bed Bath": "BBBY"}
rows = {}
for l in open(sys.argv[1]):
    r = json.loads(l); rows[r["file_id"]] = r
v = pd.DataFrame(rows.values()); dates = pd.read_csv("dates.csv", dtype={"file_id": str}).set_index("file_id")
v = v[v.q_pitch.notna()].copy()
F = ["pitch", "pitch_sd", "pause", "filler"]
for f in F: v[f] = v[f"q_{f}"] - v[f"p_{f}"]
v["stress"] = ((v[F] - v[F].mean()) / v[F].std()).mean(axis=1)
v["ticker"] = v.company.map(lambda c: next((t for k, t in T.items() if c.startswith(k)), None))
v = v.join(dates, on="file_id"); print(len(v), "calls with voice features")
v = v[v.ticker.notna() & v.date.notna()]
px = yf.download(sorted(set(v.ticker)) + ["SPY"], start="2019-12-01", end="2021-05-01", auto_adjust=True, progress=False)["Close"]
def ar(r):
    p = px.get(r.ticker)
    if p is None or p.dropna().empty: return pd.Series(dtype=float)
    d = pd.concat([p, px.SPY], axis=1).dropna(); d.columns = ["s", "m"]
    k = d.index.searchsorted(pd.Timestamp(r.date) + pd.Timedelta(days=int(r.after_close)))   # reaction day
    if k < 1 or k + 21 > len(d) or abs((d.index[k] - pd.Timestamp(r.date)).days) > 5: return pd.Series(dtype=float)
    ret = lambda a, b: (d.s.iloc[b] / d.s.iloc[a] - d.m.iloc[b] / d.m.iloc[a]) * 100
    return pd.Series({"reaction": ret(k - 1, k), "next5": ret(k, k + 5), "next20": ret(k, k + 20)})
v = v.join(v.apply(ar, axis=1)); d = v.dropna(subset=["next20"]).copy()
print(len(d), "with prices;", "no price history:", sorted(set(v.ticker) - set(d.ticker)))
rng = np.random.default_rng(1)
def test(a, b):
    r = spearmanr(a, b)[0]; n = [abs(spearmanr(rng.permutation(a), b)[0]) >= abs(r) - 1e-12 for _ in range(4000)]
    return r, (sum(n) + 1) / 4001
out = {"n": len(d)}
for y in ("next20", "next5", "reaction"):
    for x in ["stress"] + F: out[f"{x}~{y}"] = [round(z, 3) for z in test(d[x].values, d[y].values)]
hi = d.stress > d.stress.median(); out["next20 tense half, calm half"] = [round(d.next20[hi].mean(), 2), round(d.next20[~hi].mean(), 2)]
out["smallest correlation this sample could show (80% power)"] = round(np.tanh(2.8 / np.sqrt(len(d) - 3)), 2)
print(json.dumps(out, indent=1)); json.dump(out, open("result.json", "w"), indent=1)
d[["company", "ticker", "date", "after_close", "anchors", "words_qa"] + F + ["stress", "reaction", "next5", "next20"]].round(3).sort_values("stress").to_csv("calls.csv", index=False)
