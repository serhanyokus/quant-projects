# Market making in Hummingbot's backtest engine

Bitcoin, one-minute KuCoin prices, 28 October to 27 December 2026, $5,000 orders. Net result in dollars:

| Distance from the price | No fee | 0.02% fee | 0.10% fee |
| --- | --- | --- | --- |
| 0.1% | +444 | -9,645 | -38,283 |
| 0.2% | +754 | -4,938 | -23,379 |
| 0.4% | +849 | -1,597 | -9,173 |

Almost nothing is earned before fees. Bitcoin fell 39% in the period, which is hard on this strategy, and the engine keeps trading after the starting $10,000 is gone, so read the losses as cost per trade.

Install `hummingbot` in its own environment, then run `python fetch.py` and `python run.py`. It uses no exchange account and places no orders.
