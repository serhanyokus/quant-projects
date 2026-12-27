# Research workspace

Two command-line tools. Neither needs an AI key, and neither can place an order.

## Ask for a backtest in plain English

```
python ask.py "buy QQQ when price closes above the 200 day average and 63 day return is positive"
python ask.py "buy AAPL when rsi 14 is below 30, sell when rsi is above 55, stop 8%"
```

The tool prints the rules it understood before running. A sentence it cannot read in full is refused, never guessed. Signals use the close and trade at the next open, every trade pays a cost, and the last 40% of the data is kept as a test period.

It also counts how many different rules you have asked for. The more you try, the more will look good by luck.

It reads moving averages, RSI, past returns, percentage falls and rises, new highs and lows, holding periods and stops. Long trades only.

`python test_ask.py` checks that later prices never change earlier results, that stops never fill better than their price, and that unsupported questions are refused.

## Review a trade journal

```
python review.py example_journal.csv
```

It separates poor decisions from good decisions that lost money. It looks for missing stops, oversized trades, chasing, bigger trades right after a loss, early exits, ignored stops, averaging down and one-sided reasoning. It then turns the most common mistakes into at most five rules.

A price gap through a stop counts as bad luck, not as a mistake.

`example_journal.csv` is simulated: 25 made-up trades on real prices, with mistakes planted on purpose. No real money was traded.
