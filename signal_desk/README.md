# Signal Desk

**[Open the live page](https://serhanyokus.github.io/quant-projects/desk.html)**

A paper trading system that turns public insider and House trade reports into ideas. A person approves each idea before the paper account acts on it. It has no broker connection.

1. **Collect:** insider purchases for S&P 500 companies (Yahoo Finance) and stock trades from House disclosure reports.
2. **Score:** 2 points for an insider purchase over $100,000, and 1 each for a second insider, a senior executive, and more House buyers than sellers.
3. **Propose:** companies with 3 points or more, trading above their 200-day average and not already held.
4. **Approve:** you accept or reject each idea.
5. **Track:** approved orders fill at the next open. Each position risks 1% of the account and closes at its stop or after 63 trading days.

## Backtest, December 2024 to December 2026

Return above the S&P 500 fund (SPY) after 63 trading days, net of costs. Entry is three trading days after the insider's purchase.

| Group | Trades | Average | Median | t-stat by month |
| --- | --- | --- | --- | --- |
| Any purchase over $100,000 | 342 | 1.2% | 1.1% | 2.0 |
| Two or more insiders | 81 | -2.7% | -1.6% | -0.6 |
| Desk rule | 32 | 2.9% | 1.9% | 1.2 |

The desk rule is not statistically proven: 32 trades is a small sample. The test covers two years, uses today's index members, and does not include House trades or stops.

## Run

```
pip install yfinance pandas numpy
python desk.py collect
python desk.py propose
python desk.py approve 1
python desk.py update
```

House reports also need `pdftotext` (Poppler). Scanned reports are skipped. Not investment advice.

`python desk.py export` writes the data for the public page. A GitHub Action runs it every business day.
