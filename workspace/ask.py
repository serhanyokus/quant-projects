"""Ask for a backtest in plain English. No AI key, no broker, no orders.

    python ask.py "buy SPY when the 50 day average is above the 200 day average"
    python ask.py "buy AAPL when rsi 14 is below 30, sell when rsi is above 55, stop 8%"

The question is turned into rules that are printed back before anything runs. A sentence
the parser cannot read in full is refused, never guessed. Signals use the close and trade
at the next open. The first 60% of the data is the practice period, the last 40% the test.
"""
import argparse, json, os, re, sys
import numpy as np, pandas as pd

NUM = r"(\d+(?:\.\d+)?)"
CMP = r"(?:is |are |closes? |crosses? |goes |falls |drops |rises |moves )*(above|below|over|under)"
AVG = rf"(?:the |its |a )?{NUM}[- ]?(?:day|d)?[- ]?(?:simple |moving )*(?:average|ma|sma)"
RULES = [
    (rf"{AVG} {CMP} {AVG}", lambda m: ("ma", float(m[1]), sign(m[2]), float(m[3]))),
    (rf"(?:the |its )?(?:price|close|it) {CMP} {AVG}", lambda m: ("ma", 1.0, sign(m[1]), float(m[2]))),
    (rf"(?:the |its )?rsi ?{NUM}? ?{CMP} {NUM}", lambda m: ("rsi", float(m[1] or 14), sign(m[2]), float(m[3]))),
    (rf"(?:the |its |it )?(?:{NUM}[- ]day )(?:return|momentum) (?:is )?(positive|negative)", lambda m: ("ret", float(m[1]), 1 if m[2] == "positive" else -1, 0.0)),
    (rf"(?:it |price )?(?:falls|drops|is down|fell) (?:more than )?{NUM} ?% in {NUM} days?", lambda m: ("ret", float(m[2]), -1, -float(m[1]) / 100)),
    (rf"(?:it |price )?(?:rises|gains|is up|rose) (?:more than )?{NUM} ?% in {NUM} days?", lambda m: ("ret", float(m[2]), 1, float(m[1]) / 100)),
    (rf"(?:it |price )?(?:makes|hits|sets|closes at) (?:a |its )?(?:new )?{NUM}[- ]day (high|low)", lambda m: ("brk", float(m[1]), 1 if m[2] == "high" else -1, 0.0)),
]
sign = lambda w: 1 if w in ("above", "over") else -1


def parse(q):
    s = re.sub(r"\s+", " ", q.strip().rstrip(".?!")); low = s.lower()
    m = re.search(r"\b(?:buy|long|own|hold) (?:the )?\$?([A-Za-z^][A-Za-z0-9.\-=^]{0,11})\b", s)
    if not m: raise ValueError("start with 'buy TICKER when ...'")
    spec, rest = {"ticker": m[1].upper(), "entry": [], "exit": [], "stop": None, "days": None}, low[m.end():].strip()
    if re.search(r"\b(short|leverage|margin|option)", low): raise ValueError("only long trades without borrowing are supported")
    def cut(pat, key, f):
        nonlocal rest
        k = re.search(pat, rest)
        if k: spec[key] = f(k); rest = (rest[:k.start()] + " " + rest[k.end():]).strip()
    cut(rf",? ?(?:and |with )?(?:an? )?(?:{NUM} ?% stop(?: loss)?|stop(?: loss)?(?: at| of)? {NUM} ?%)", "stop", lambda k: float(k[1] or k[2]) / 100)
    cut(rf",? ?(?:and )?(?:hold(?:ing)? (?:it )?for|for|sell after|exit after) {NUM} days?", "days", lambda k: int(float(k[1])))
    part = re.split(r",? ?(?:and )?(?:then )?\b(?:sell|exit|close) (?:it )?(?:when|if)\b", rest)
    if len(part) > 2: raise ValueError("use one 'sell when'")
    for key, text in zip(("entry", "exit"), part):
        text = re.sub(r"^\s*(?:when|if|while|whenever)\b", "", text).strip(" ,")
        if not text: continue
        for c in re.split(r",? and |, ", text):
            hit = next((f(k) for p, f in RULES for k in [re.fullmatch(p, c.strip())] if k), None)
            if hit is None: raise ValueError(f"could not read: '{c.strip()}'")
            spec[key].append(hit)
    if not spec["entry"]: raise ValueError("no entry rule found after 'when'")
    if spec["stop"] is not None and not 0 < spec["stop"] < 1: raise ValueError("stop must be between 0 and 100%")
    return spec


def words(s):
    def one(r):
        k, a, d, b = r; w = "above" if d > 0 else "below"
        return {"ma": f"{'close' if a == 1 else f'{a:.0f}-day average'} {w} {b:.0f}-day average", "rsi": f"RSI({a:.0f}) {w} {b:g}",
                "ret": f"{a:.0f}-day return {w} {b:.0%}", "brk": f"new {a:.0f}-day {'high' if d > 0 else 'low'} at the close"}[k]
    out = [f"Buy {s['ticker']} at the next open when: " + " and ".join(map(one, s["entry"]))]
    ex = [" and ".join(map(one, s["exit"]))] if s["exit"] else []
    if s["days"]: ex.append(f"{s['days']} trading days have passed")
    if not ex: ex = ["the entry rule stops being true"]
    if s["stop"]: ex.append(f"the low is {s['stop']:.0%} under the entry price (filled at the stop, or at the open if lower)")
    return "\n".join(out + ["Sell when: " + ", or ".join(ex)])


def mask(rules, d):
    c, ok = d.Close, pd.Series(True, d.index)
    for k, a, g, b in rules:
        a = int(a)
        if k == "ma": x = c.rolling(a).mean() - c.rolling(int(b)).mean()
        elif k == "rsi":
            z = c.diff(); up, dn = z.clip(lower=0).ewm(alpha=1 / a, min_periods=a).mean(), (-z.clip(upper=0)).ewm(alpha=1 / a, min_periods=a).mean()
            x = 100 - 100 / (1 + up / dn) - b
        elif k == "ret": x = c.pct_change(a) - b
        else: x = (c - c.shift(1).rolling(a).max()) if g > 0 else (c - c.shift(1).rolling(a).min())
        ok &= (x * g > 0)
    return ok


def run(s, d, cost=.0005):
    ent, ext = mask(s["entry"], d).values, (mask(s["exit"], d).values if s["exit"] else None)
    o, l, c = d.Open.values, d.Low.values, d.Close.values
    r, trades, pos, px, i0 = np.zeros(len(d)), [], 0, 0, 0
    for i in range(1, len(d)):
        out = None
        if pos:
            leave = (ext[i - 1] if ext is not None else (not ent[i - 1] and not s["days"])) or (s["days"] and i - i0 >= s["days"])
            if leave: out = o[i]
            elif s["stop"] and l[i] <= px * (1 - s["stop"]): out = min(o[i], px * (1 - s["stop"]))
            r[i] = (out or c[i]) / c[i - 1] - 1 - (cost if out else 0)
            if out: trades.append((d.index[i0], d.index[i], px, out)); pos = 0
        elif ent[i - 1] and not (ext is not None and ext[i - 1]):
            pos, px, i0 = 1, o[i], i; r[i] = c[i] / o[i] - 1 - cost
            if s["stop"] and l[i] <= px * (1 - s["stop"]):
                out = px * (1 - s["stop"]); r[i] = out / o[i] - 1 - 2 * cost; trades.append((d.index[i], d.index[i], px, out)); pos = 0
    t = pd.DataFrame(trades, columns=["bought", "sold", "entry", "exit"]); t["net"] = t.exit / t.entry * (1 - cost) ** 2 - 1
    return pd.Series(r, d.index), t


def stats(r):
    e = (1 + r).cumprod(); y = len(r) / 252
    return {"yearly return": f"{e.iloc[-1] ** (1 / y) - 1:.1%}", "volatility": f"{r.std() * 252 ** .5:.1%}",
            "sharpe": f"{r.mean() / r.std() * 252 ** .5:.2f}" if r.std() > 0 else "-", "worst drop": f"{(e / e.cummax().clip(lower=1) - 1).min():.1%}"}


def verdict(r, bh, t, cut):
    a, b = r[cut:], bh[cut:]; n = int((t.sold >= cut).sum()) if len(t) else 0
    x = a - b; se = x.rolling(21).sum().dropna().iloc[::21]; tt = se.mean() / se.std() * len(se) ** .5 if se.std() > 0 else 0
    sh = lambda z: z.mean() / z.std() * 252 ** .5 if z.std() > 0 else 0
    if n < 20: w = f"Too few trades to judge: {n} closed in the test period."
    elif tt > 2: w = "Beat holding in the test period by more than chance would usually give."
    elif sh(a) > sh(b): w = "Smoother than holding in the test period, but the return gap could be luck."
    else: w = "No better than holding in the test period."
    return w + f" (t-stat of the monthly gap {tt:.1f}, {n} trades)"


def main():
    p = argparse.ArgumentParser(); p.add_argument("question"); p.add_argument("--start", default="2005-01-01"); p.add_argument("--end"); p.add_argument("--cost", type=float, default=5, help="basis points per side"); p.add_argument("--log", default="asked.jsonl")
    a = p.parse_args()
    try: s = parse(a.question)
    except ValueError as e: sys.exit(f"Not run: {e}.")
    print(words(s), "\n")
    import yfinance as yf
    d = yf.download(s["ticker"], start=a.start, end=a.end, auto_adjust=True, progress=False)
    if d.empty: sys.exit(f"Not run: no prices for {s['ticker']}.")
    d.columns = d.columns.get_level_values(0); d = d.dropna()
    if len(d) < 750: sys.exit("Not run: less than three years of prices.")
    r, t = run(s, d, a.cost / 1e4); bh = d.Close.pct_change().fillna(0); cut = d.index[int(len(d) * .6)]
    tab = pd.DataFrame({"rule, practice": stats(r[:cut]), "hold, practice": stats(bh[:cut]), "rule, test": stats(r[cut:]), "hold, test": stats(bh[cut:])})
    print(tab.to_string(), f"\n\nPractice {d.index[0].date()} to {cut.date()}, test to {d.index[-1].date()}. {len(t)} trades, {(t.net > 0).mean() if len(t) else 0:.0%} won, {a.cost:g} bp per side. Cash earns nothing.")
    print("\n" + verdict(r, bh, t, cut))
    key = json.dumps({**s, "ticker": s["ticker"]}, sort_keys=True); old = {l.strip() for l in open(a.log)} if os.path.exists(a.log) else set()
    if key not in old: open(a.log, "a").write(key + "\n")
    n = len(old | {key}); print(f"\nDifferent rules asked so far: {n}. With no real edge, about {n * .025:.1f} of them would still show a t-stat above 2.")


if __name__ == "__main__":
    main()
