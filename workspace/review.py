"""Reviews a trade journal: which decisions were poor, and which were sound but lost anyway.

    python review.py journal.csv

Columns: ticker, bought, entry, sold, exit, shares, stop, target, reason, against, account
Every flag uses only what was known when the decision was made. The result of a trade never
counts as a mistake. Prices come from Yahoo Finance.
"""
import sys
import numpy as np, pandas as pd

MAX_RISK = .01
TEXT = {"no stop": "Write the stop before the order. No stop, no trade.",
        "too big": f"Risk at most {MAX_RISK:.0%} of the account: shares = {MAX_RISK:.0%} x account / (entry - stop).",
        "chased": "If the stock has run more than 1.5 normal weekly moves in five days, wait for a new setup.",
        "revenge": "After a loss, wait three trading days before adding risk, and never raise the size.",
        "left early": "Sell at the stop, the target or because the written reason broke. Note which one.",
        "ignored stop": "Place the stop as an order. Do not move it down.",
        "averaged down": "Add only to a position that is above its entry price.",
        "one-sided": "Write the best argument against the trade before buying."}


def review(j, px):
    j = j.copy(); j["bought"], j["sold"] = pd.to_datetime(j.bought), pd.to_datetime(j.sold); j = j.sort_values("bought").reset_index(drop=True)
    flags = []
    for i, t in j.iterrows():
        p = px[t.ticker].dropna(); before = p[p.index < t.bought]; f = []; vol = before.pct_change().tail(60).std() * 5 ** .5
        risk = lambda x: x.shares * ((x.entry - x.stop) if x.stop > 0 else x.entry * .2) / x.account        # no stop: assume a 20% fall
        if not t.stop > 0: f.append("no stop")
        if risk(t) > MAX_RISK * 1.1: f.append("too big")
        if before.iloc[-1] / before.iloc[-6] - 1 > 1.5 * vol: f.append("chased")
        past = j[(j.sold <= t.bought) & (j.exit < j.entry) & (j.index != i)]
        near = past[[np.busday_count(s.date(), t.bought.date()) <= 3 for s in past.sold]] if len(past) else past
        if len(near) and risk(t) > near.apply(risk, axis=1).max() * 1.2: f.append("revenge")
        held = p[(p.index >= t.bought) & (p.index < t.sold)]
        if t.stop > 0 and t.exit < t.stop * .97:                     # a gap through the stop is bad luck, not a mistake
            if (held < t.stop).any(): f.append("ignored stop")
        elif t.exit > (t.stop if t.stop > 0 else 0) * 1.01 and not (t.target > 0 and t.exit >= t.target * .99) and "reason broke" not in str(t.get("exit_note", "")): f.append("left early")
        open_ = j[(j.ticker == t.ticker) & (j.bought < t.bought) & (j.sold > t.bought)]
        if len(open_) and t.entry < open_.entry.min(): f.append("averaged down")
        if len(str(t.against).strip()) < 10 or str(t.against) == "nan": f.append("one-sided")
        flags.append(f)
    j["mistakes"] = flags; j["pnl"] = (j.exit - j.entry) * j.shares
    j["kind"] = [("flawed" if f else "sound") + (" win" if x > 0 else " loss") for f, x in zip(flags, j.pnl)]
    return j


def report(j):
    k = j.groupby("kind").pnl.agg(["count", "sum"]).reindex(["sound win", "sound loss", "flawed win", "flawed loss"]).fillna(0)
    print(k.rename(columns={"count": "trades", "sum": "profit"}).round(0).astype(int).to_string())
    print("\nSound losses are the cost of trading. Flawed wins are the dangerous ones: they reward the mistake.\n")
    e = j.explode("mistakes").dropna(subset="mistakes"); m = e.groupby("mistakes").pnl.agg(["count", "sum"]).sort_values("count", ascending=False)
    print(m.rename(columns={"count": "times", "sum": "profit of those trades"}).round(0).astype(int).to_string(), "\n\nRules for the next trades:")
    for n, x in enumerate(m.index[:5], 1): print(f"{n}. {TEXT[x]} ({m['count'][x]} times)")


if __name__ == "__main__":
    import yfinance as yf
    j = pd.read_csv(sys.argv[1]); T = sorted(set(j.ticker))
    px = yf.download(T, start=(pd.to_datetime(j.bought).min() - pd.Timedelta(days=150)).date(), auto_adjust=False, progress=False)["Close"]
    j = review(j, px); print(j[["ticker", "bought", "sold", "pnl", "kind", "mistakes"]].to_string(index=False), "\n"); report(j)
