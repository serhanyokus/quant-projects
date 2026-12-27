# quant-projects

Python projects on backtesting, risk and equity research. Which strategies still work on data they were not chosen on?

**Site:** https://serhanyokus.github.io/quant-projects

![Summary](figures/summary.png)

## Notebooks

1. **MA crossover backtest** - 50/200 day moving average rule on SPY vs buy and hold, with costs and an out of sample check of the parameters.
2. **Monte Carlo VaR / ES** - simulated 12 month returns for a 4 asset portfolio (normal and bootstrap), plus a stress test.
3. **Markowitz efficient frontier** - long-only optimisation with scipy, max Sharpe portfolio, CML, bootstrap of the weights.
4. **Pairs trading** - cointegration test on KO/PEP and a z-score trading rule tested out of sample.
5. **Quant Research Lab** - walk-forward portfolios, trend-following, pairs, factor search, volatility models and a THYAO valuation, about 70 instruments, 2005-2026.
6. **Optiver volatility** - LightGBM on Kaggle order-book data for 112 stocks. RMSPE 0.235 vs 0.341 for a no-change baseline.
7. **Market making simulation** - fixed quotes vs the Avellaneda-Stoikov rule on simulated prices, with and without informed traders.
8. **[Signal Desk](signal_desk/)** - a paper trading system that turns insider and House trade reports into ideas a person approves. No broker connection. `institutions.py` adds what large holders and ARK funds did with a stock.
9. **[Bull vs bear debate](debate/)** - AI roles argue over a US company's SEC filings and a referee decides. Every figure is checked against the filed facts.
10. **[Research workspace](workspace/)** - ask for a backtest in plain English, and review a trade journal for poor decisions rather than bad luck.
11. **[Executive voice test](checks/earnings_voice/)** - does a tense voice on an earnings call predict the stock? 44 real recordings, and the answer here is no.

Market data comes from Yahoo Finance through `yfinance`. Notebook 6 needs the Kaggle competition data, and notebook 7 uses simulated prices.

## Running

The easiest way is Google Colab: open a notebook from the `notebooks` folder and run all cells. To run locally:

```
pip install -r requirements.txt
jupyter notebook
```

`checks/` has a NautilusTrader cross-check of one backtest and a test of the Kronos forecasting model, plus the Freqtrade strategy used for the Bitcoin test. `checks/hummingbot/` tests market making on 60 days of one-minute Bitcoin prices in Hummingbot's own engine. Run notebook 5 from the `notebooks` folder first, then run the checks from there too, e.g. `python ../checks/nautilus_check.py`.

## Limits

The stock list holds companies that are large today (survivorship bias), costs are fixed, and Yahoo data changes slightly between downloads. Not investment advice.
