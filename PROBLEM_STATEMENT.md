# Monte Carlo Portfolio Risk and Backtesting

## Problem statement

Build a reproducible Python research pipeline that compares simple allocation rules across US equities, long-term US Treasury bonds and gold. Backtest the rules on historical adjusted prices after transaction costs. Use Monte Carlo simulations to estimate possible losses and drawdowns, then evaluate whether the risk estimates agree with subsequent historical outcomes.

The research question is: **How do portfolio allocation and simulation assumptions affect realized risk, risk-adjusted performance and the reliability of loss forecasts?**

A valid result can show that a proposed method underperforms a simple baseline. Success means a correct, reproducible experiment and an honest explanation of its findings.

## Existing starting point

The project extends an earlier single-script correlated-return simulation.

It downloads a trailing ten-year return history for SPY/TLT/GLD, estimates the mean and covariance, simulates 10,000 correlated one-year buy-and-hold paths, and reports loss probability, 95% VaR and expected shortfall. It uses initial weights of 60%/20%/20% and a seed of 42. Holdings compound separately, so the simulated weights drift.

The original starter does not implement a historical portfolio backtest, Sharpe/Sortino ratios, a train/development/test protocol or block-bootstrap comparisons. This new project now implements those components in separate Python modules, with a completed data-to-report run and 15 passed checks. See README.md, FINDINGS.md and docs/results/final/REPORT.md. Modelled probabilities remain conditional on assumptions and are not established as reliable future forecasts.

## Data specification

Target daily history: **2006-01-01 through 2025-12-31**, plus a short preceding buffer for calculating the first return. Verify actual coverage before freezing the dataset.

| Ticker | Research exposure | Issuer reference |
|---|---|---|
| SPY | US large-cap equities / S&P 500 | [State Street](https://www.ssga.com/us/en/intermediary/capabilities/spdr-core-equity-etfs/spy-sp-500) |
| TLT | US Treasury bonds with remaining maturities over 20 years | [iShares](https://www.ishares.com/us/products/239454/ishares-20-year-treasury-bond-etf) |
| GLD | Gold bullion price exposure, less fund expenses | [State Street](https://www.ssga.com/us/en/intermediary/etfs/spdr-gold-shares-gld) |

Use Yahoo Finance data accessed through [`yfinance.download`](https://ranaroussi.github.io/yfinance/reference/api/yfinance.download.html). Specify `auto_adjust=True` explicitly and use its adjusted Close series. The API's end date is exclusive, so use `end="2026-01-01"` to request history through 2025. Yahoo's [adjusted-close explanation](https://help.yahoo.com/kb/SLN28256.html) describes the split and distribution adjustments.

Use the daily `RF` column from the Fama/French daily factor file in the [Kenneth French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) for the risk-free return. Convert percentage units to decimal returns and align dates explicitly. Do not substitute an annual Treasury yield directly for a daily return.

Save a fixed local snapshot of prices, returns and the risk-free series, with download timestamps, data-source URLs, package versions, ticker order and file hashes. The original local snapshot contained 5,031 daily observations from 2006-01-03 through 2025-12-31. This repository omits the raw data; its provenance and hashes are in `docs/data_manifest.json`. A fresh run downloads data from the original providers.

Check duplicate dates, nonpositive prices, nonfinite returns, corporate-action anomalies and missing sessions. Do not invent prices with forward filling. Investigate missing asset data rather than silently treating a multi-day interval as a one-day return. Calculate percentage returns with filling disabled. Avoid adding distributions a second time after using dividend-adjusted returns.

## Portfolio rules

Freeze these four comparison rules before final evaluation:

1. **SPY buy-and-hold:** benchmark exposure.
2. **Equal weight:** one-third in each asset; rebalance monthly.
3. **Fixed diversified allocation:** 60%SPY,20%TLT,20%GLD; rebalance monthly.
4. **Inverse volatility:** weights proportional to the inverse of each asset's trailing 252-session return volatility; normalize to sum to 1 and rebalance monthly.

Use long-only weights, no borrowing and a common starting capital. Inverse volatility is a simple risk-based allocation rule, not a claim of optimality or equal risk contribution. Between rebalances, allow weights to drift with asset returns.

For an explicit timing convention, form a rebalance decision after a month-end close, execute at the next session's close, and apply the new holdings only to subsequent returns. Explain that adjusted-close execution is a simplified research model. Charge costs on traded notional, including initial purchases, rather than on the entire portfolio every day. Report cost sensitivities of 1,5 and 10 basis points per unit of traded notional.

## Development and final evaluation

| Period | Purpose |
|---|---|
| 2006-2014 | Data exploration, implementation checks and initial modelling |
| 2015-2019 | Development comparison; choose and document lookbacks and other settings |
| 2020-2025 | Reserved final evaluation after freezing the procedure |

For final walk-forward evaluation, a model may update estimates using observations already available at each decision date, including earlier dates within 2020-2025. It may not use subsequent observations, select a new rule from final results or tune settings after inspecting final performance. Describe the experiment as a retrospective backtest of a selected surviving ETF universe; it does not establish performance across every historically available asset.

## Simulation experiments

Compare two models fitted only on the observations available at a forecast date:

- **Correlated Gaussian returns:** estimate a mean vector and covariance matrix and draw the assets jointly.
- **Moving-block bootstrap:** sample contiguous blocks of historical daily return vectors. Use the same sampled blocks across all assets to retain their joint behavior; do not bootstrap each asset independently. A 20-session block is a starting development choice to evaluate and freeze.

Use 10,000 seeded scenarios. For illustrations, simulate 252-session paths and enforce the same holdings/rebalancing conventions as the historical comparison. For risk calibration, forecast one-session 95% and 99% VaR using only earlier observations and compare each forecast with the subsequent realized portfolio loss. Report breach counts and rates with uncertainty. One-year outcome distributions and one-day VaR forecasts have different horizons and must be labelled separately.

Stress volatility and correlation assumptions. For a valid correlation stress, a convex mixture of the estimated correlation matrix with an all-ones correlation matrix preserves a unit diagonal and positive semidefiniteness. Test predetermined mixing strengths and volatility multipliers. Do not infer a guaranteed probability of a future crash from any model.

## Evaluation and deliverables

Historical performance: CAGR, annualized volatility, Sharpe ratio, Sortino ratio, maximum drawdown, turnover and transaction costs. Define daily excess returns, the downside target and the 252-session annualization convention explicitly. Avoid reporting an undefined Sharpe or Sortino as a finite value when its denominator is zero.

Simulation and risk: loss probability, terminal-value distribution, drawdown distribution,95%/99% VaR and expected shortfall. State the loss sign convention and forecast horizon. Quantile estimates and breach rates have sampling uncertainty, particularly in the tails.

Produce an equity-curve chart, a drawdown chart, simulation distributions, a risk-calibration table and a comparison table before/after costs. Report weak or negative results alongside favorable ones.

Finish with runnable code, frozen configuration, data provenance, meaningful checks and a short research report explaining assumptions and limitations. Verify that changing future data cannot alter earlier decisions and that hand-calculated examples agree with portfolio accounting and cost calculations.

## Build order

1. Freeze and validate the data snapshot.
2. Implement the SPY, equal-weight and fixed-allocation historical baselines.
3. Add performance ratios, transaction costs and inverse-volatility allocation.
4. Extend the existing Gaussian simulator and add the joint block bootstrap.
5. Freeze the procedure, run final walk-forward evaluation and write the report.

Mean reversion is an optional later extension. It is not needed for the first version of this project.
