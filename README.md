# quant-projects

Some Python notebooks I made while learning quant finance.

1. **MA crossover backtest** - 50/200 day moving average rule on SPY vs buy and hold, with costs and an out of sample check of the parameters.
2. **Monte Carlo VaR / ES** - simulated 12 month returns for a 4 asset portfolio (normal and bootstrap), plus a stress test.
3. **Markowitz efficient frontier** - long-only optimisation with scipy, max Sharpe portfolio, CML, bootstrap of the weights.
4. **Pairs trading** - cointegration test on KO/PEP and a z-score trading rule tested out of sample.

All data comes from Yahoo Finance through `yfinance`.

## Running

The easiest way is Google Colab: open a notebook from the `notebooks` folder and run all cells. To run locally:

```
pip install -r requirements.txt
jupyter notebook
```
