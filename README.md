# Quant projects in Python

Four self-contained notebooks covering a full quant workflow: a trading signal, portfolio risk, portfolio construction and a market-neutral strategy.

**Live demo:** `index.html` shows each project with an interactive chart drawn in the browser from simulated prices. Turn on GitHub Pages (Settings → Pages → Deploy from branch → `main` / root) to view it online.

| Notebook | What it does | Concepts |
| --- | --- | --- |
| [01 MA crossover backtester](notebooks/01_ma_crossover_backtester.ipynb) | Moving-average trend rule vs buy & hold, with transaction costs and an in-sample / out-of-sample parameter test | look-ahead bias, transaction costs, overfitting |
| [02 Monte Carlo portfolio risk](notebooks/02_monte_carlo_portfolio_risk.ipynb) | 10,000 simulated 12-month paths for a multi-asset portfolio; VaR, Expected Shortfall, drawdown, stress test | VaR vs ES, fat tails (bootstrap), correlation stress |
| [03 Markowitz efficient frontier](notebooks/03_markowitz_efficient_frontier.ipynb) | Long-only efficient frontier, minimum-variance and max-Sharpe portfolios, capital market line, bootstrap of weights | mean-variance optimisation, CML, estimation error |
| [04 Pairs trading with cointegration](notebooks/04_pairs_trading_cointegration.ipynb) | KO/PEP pair: Engle-Granger test, hedge ratio, OU half-life, z-score trading on an out-of-sample period | cointegration, mean reversion, market neutrality |

## Run
Open a notebook in Google Colab (File → Open notebook → GitHub tab, or upload it) and choose Runtime → Run all.
Or locally:

```bash
pip install -r requirements.txt
jupyter notebook notebooks/
```

Price data comes from Yahoo Finance through `yfinance`. Tickers and dates are in the settings cell at the top of each notebook; Borsa İstanbul tickers end in `.IS`.

Setting the environment variable `USE_SYNTHETIC=1` runs the notebooks on random test prices for offline checks; those results are not meaningful.

## Libraries
pandas, numpy, matplotlib, yfinance, scipy (03), statsmodels (04).
