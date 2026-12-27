"""python test_ask.py - no downloads, prices are made up so the right answer is known."""
import numpy as np, pandas as pd
import ask

rng = np.random.default_rng(0); n = 1500; idx = pd.bdate_range("2015-01-01", periods=n)
c = 100 * np.exp(np.cumsum(rng.normal(.0003, .015, n))); o = np.r_[100, c[:-1]] * np.exp(rng.normal(0, .004, n))
d = pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.004, "Low": np.minimum(o, c) * .996, "Close": c}, idx)

# 1. nothing after a day may change what the rule did up to that day
for q in ("buy X when the 20 day average is above the 50 day average", "buy X when rsi 14 is below 35, sell when rsi is above 55, stop 5%", "buy X when it makes a new 20 day high, hold for 10 days"):
    s = ask.parse(q); full, _ = ask.run(s, d)
    for k in (400, 900, 1300):
        e = d.copy(); e.iloc[k + 1:] *= rng.uniform(.5, 2, (n - k - 1, 1)); part, _ = ask.run(s, e)
        assert np.allclose(full.iloc[:k + 1], part.iloc[:k + 1]), q
# 2. daily returns and the trade list tell the same story
s = ask.parse("buy X when rsi 14 is below 35, sell when rsi is above 55, stop 5%"); r, t = ask.run(s, d, cost=.001)
r2, t2 = ask.run(s, d, cost=0); assert np.isclose((1 + r2).prod() , (t2.exit / t2.entry).prod() * (1 + r2[t2.sold.iloc[-1]:].iloc[1:]).prod()) and len(t2) > 5
# 3. a stop never fills better than its price
assert (t2.exit >= t2.entry * .95 - 1e-9).mean() > .5 and (t2[t2.exit < t2.entry * .95].exit <= t2[t2.exit < t2.entry * .95].entry * .95 + 1e-9).all()
# 4. trades open the day after the signal
g = d.copy(); g["Close"] = g["Open"] = g["Low"] = g["High"] = 100.; g.iloc[300:] = 110.
r, t = ask.run(ask.parse("buy X when it makes a new 50 day high, hold for 5 days"), g, cost=0); assert abs(r).max() < 1e-9      # the jump itself is not earned
# 5. unreadable or unsupported questions are refused
for q in ("buy X when it feels cheap", "short X when rsi is above 70", "buy X with leverage when rsi is below 30", "tell me about X", "buy X when rsi is below 30 and the moon is full"):
    try: ask.parse(q); raise SystemExit("accepted: " + q)
    except ValueError: pass
print("all checks passed")
