# Development research results

Evaluation: 2015-01-01 through 2019-12-31. Dataset: 2006-01-03 through 2025-12-31, 5,031 daily returns.

## Historical results after transaction costs

| policy | cagr | annualized_volatility | sharpe | sortino | max_drawdown | annualized_traded_notional |
|---|---|---|---|---|---|---|
| spy_buy_hold | 11.57% | 13.42% | 0.808 | 1.122 | -19.35% | 0.200 |
| equal_weight | 7.29% | 6.93% | 0.905 | 1.306 | -9.81% | 0.484 |
| fixed_60_20_20 | 9.19% | 7.74% | 1.045 | 1.493 | -10.67% | 0.470 |
| inverse_volatility | 7.38% | 7.04% | 0.903 | 1.296 | -9.88% | 0.551 |

Primary costs are 5 basis points per unit of actual traded notional; metrics.csv includes 0,1,5 and 10 bps. Turnover is total absolute traded notional / pre-trade NAV, annualized; it is not divided by 2. Initial purchases are charged, and ending holdings are marked to market without forced liquidation.

## Monte Carlo comparison

10,000 scenarios per model and portfolio, each spanning 252 trading sessions. Forecast origin: 2014-12-31; horizon end: 2015-12-31. This is a retrospective forecast from the start of the evaluation period, not a forecast made today.

| method | policy | loss_probability | var_95_dollars | es_95_dollars | actual_terminal_percentile |
|---|---|---|---|---|---|
| gaussian | spy_buy_hold | 13.52% | 5533.891 | 9702.071 | 15.89% |
| gaussian | equal_weight | 2.76% | -1668.299 | 844.378 | 0.71% |
| gaussian | fixed_60_20_20 | 2.76% | -1780.682 | 896.000 | 1.80% |
| gaussian | inverse_volatility | 0.99% | -3986.921 | -1568.763 | 0.19% |
| block_bootstrap | spy_buy_hold | 7.49% | 1973.206 | 6039.739 | 9.36% |
| block_bootstrap | equal_weight | 1.69% | -2312.597 | -262.831 | 0.29% |
| block_bootstrap | fixed_60_20_20 | 1.45% | -3250.462 | -841.065 | 0.77% |
| block_bootstrap | inverse_volatility | 0.44% | -4556.422 | -2579.817 | 0.04% |

One-year VaR/ES here are signed dollar losses relative to initial capital. A negative VaR denotes a modelled gain at that quantile. Simulation portfolio accounting uses the historical calendar, next-session-close execution, drifting weights and the same cost rule; inverse-volatility weights update from each scenario's own past returns.

## Daily risk calibration

| method | policy | confidence | observations | breaches | breach_rate | nominal_breach_rate |
|---|---|---|---|---|---|---|
| gaussian | equal_weight | 95.00% | 1258 | 69 | 5.48% | 5.00% |
| gaussian | equal_weight | 99.00% | 1258 | 20 | 1.59% | 1.00% |
| gaussian | fixed_60_20_20 | 95.00% | 1258 | 63 | 5.01% | 5.00% |
| gaussian | fixed_60_20_20 | 99.00% | 1258 | 24 | 1.91% | 1.00% |
| gaussian | inverse_volatility | 95.00% | 1258 | 73 | 5.80% | 5.00% |
| gaussian | inverse_volatility | 99.00% | 1258 | 28 | 2.23% | 1.00% |
| gaussian | spy_buy_hold | 95.00% | 1258 | 72 | 5.72% | 5.00% |
| gaussian | spy_buy_hold | 99.00% | 1258 | 34 | 2.70% | 1.00% |
| historical_bootstrap | equal_weight | 95.00% | 1258 | 72 | 5.72% | 5.00% |
| historical_bootstrap | equal_weight | 99.00% | 1258 | 18 | 1.43% | 1.00% |
| historical_bootstrap | fixed_60_20_20 | 95.00% | 1258 | 65 | 5.17% | 5.00% |
| historical_bootstrap | fixed_60_20_20 | 99.00% | 1258 | 12 | 0.95% | 1.00% |
| historical_bootstrap | inverse_volatility | 95.00% | 1258 | 74 | 5.88% | 5.00% |
| historical_bootstrap | inverse_volatility | 99.00% | 1258 | 21 | 1.67% | 1.00% |
| historical_bootstrap | spy_buy_hold | 95.00% | 1258 | 63 | 5.01% | 5.00% |
| historical_bootstrap | spy_buy_hold | 99.00% | 1258 | 13 | 1.03% | 1.00% |

Daily risk forecasts use only the preceding 252 returns and the holdings known at the previous close. Breaches compare simulated one-session loss quantiles with realized gross portfolio losses, excluding transaction costs. Historical performance ratios use net returns after costs. At one session, block bootstrap becomes joint-row historical resampling. The calibration CSV provides descriptive 95% moving-block bootstrap intervals (20-session blocks,1000 replicates); these are not a guarantee of future coverage or a multiple-testing-adjusted hypothesis test.

## Stress scenarios: fixed 60/20/20

| scenario | loss_probability | var_95_dollars | es_95_dollars |
|---|---|---|---|
| base | 2.76% | -1780.682 | 896.000 |
| volatility_x 1.5 | 10.55% | 3779.859 | 7513.531 |
| volatility_x 2.0 | 18.52% | 9109.945 | 13770.296 |
| correlation_mix_0.25 | 6.78% | 1179.864 | 4414.782 |
| correlation_mix_0.5 | 10.22% | 3506.031 | 7167.722 |

## Interpretation and limitations

Compare baseline and risk-based results without choosing a winner solely from the final test. Higher realized return can accompany greater drawdown or turnover. A VaR breach rate above its nominal 1% or 5% level can indicate underestimated tail risk, but uncertainty and temporal dependence must be considered. A realized one-year outcome falling inside a simulation band does not validate the full model.

These are retrospective, nominal USD, pre-tax research results for three selected surviving ETFs. Adjusted closes are a total-return proxy with reinvested distributions; distributions are not added twice. Orders are simplified close executions, with a full-session delay after month-end signals; intraday spreads, market impact, taxes and actual dividend cash timing are not modelled. No leverage or shorting is used.

Gaussian draws assume time-independent return vectors with estimated means/covariances; impossible asset losses are rejected rather than clipped. The moving-block bootstrap can only resample regimes present in its 252-session fitting window and retains dependence only within sampled blocks. Forecast means, volatility and correlations can change out of sample. Equity simulation bands are pointwise and are not simultaneous path confidence bands. Tail estimates have Monte Carlo sampling error.

Sharpe uses daily excess returns over the aligned French RF series and sqrt(252) annualization; Sortino uses the same daily RF downside target and includes all sessions in downside deviation. The ratios are descriptive conventions, not statistical significance tests. Historical ETF and risk-free series can be revised; the manifest fixes the snapshot used here.

## Reproduction

See README.md and frozen_design.json. CSV files contain complete results and timestamps. Charts: backtest.png, simulation.png and risk_calibration.png.