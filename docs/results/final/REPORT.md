# Final research results

Evaluation: 2020-01-01 through 2025-12-31. Dataset: 2006-01-03 through 2025-12-31, 5,031 daily returns.

## Historical results after transaction costs

| policy | cagr | annualized_volatility | sharpe | sortino | max_drawdown | annualized_traded_notional |
|---|---|---|---|---|---|---|
| spy_buy_hold | 15.02% | 20.74% | 0.642 | 0.903 | -33.72% | 0.167 |
| equal_weight | 9.99% | 11.09% | 0.659 | 0.942 | -22.96% | 0.475 |
| fixed_60_20_20 | 12.21% | 13.30% | 0.720 | 1.018 | -22.94% | 0.442 |
| inverse_volatility | 9.22% | 11.03% | 0.599 | 0.853 | -22.87% | 0.581 |

Primary costs are 5 basis points per unit of actual traded notional; metrics.csv includes 0,1,5 and 10 bps. Turnover is total absolute traded notional / pre-trade NAV, annualized; it is not divided by 2. Initial purchases are charged, and ending holdings are marked to market without forced liquidation.

## Monte Carlo comparison

10,000 scenarios per model and portfolio, each spanning 252 trading sessions. Forecast origin: 2019-12-31; horizon end: 2020-12-30. This is a retrospective forecast from the start of the evaluation period, not a forecast made today.

| method | policy | loss_probability | var_95_dollars | es_95_dollars | actual_terminal_percentile |
|---|---|---|---|---|---|
| gaussian | spy_buy_hold | 1.42% | -6890.696 | -1672.630 | 19.59% |
| gaussian | equal_weight | 0.08% | -8968.833 | -6251.748 | 52.96% |
| gaussian | fixed_60_20_20 | 0.02% | -11715.294 | -8735.435 | 30.56% |
| gaussian | inverse_volatility | 0.07% | -9024.484 | -6204.383 | 39.14% |
| block_bootstrap | spy_buy_hold | 1.55% | -5918.156 | -897.030 | 23.76% |
| block_bootstrap | equal_weight | 0.06% | -9286.750 | -6811.172 | 56.29% |
| block_bootstrap | fixed_60_20_20 | 0.02% | -12165.952 | -9524.583 | 36.59% |
| block_bootstrap | inverse_volatility | 0.04% | -9295.575 | -6953.574 | 42.71% |

One-year VaR/ES here are signed dollar losses relative to initial capital. A negative VaR denotes a modelled gain at that quantile. Simulation portfolio accounting uses the historical calendar, next-session-close execution, drifting weights and the same cost rule; inverse-volatility weights update from each scenario's own past returns.

## Daily risk calibration

| method | policy | confidence | observations | breaches | breach_rate | nominal_breach_rate |
|---|---|---|---|---|---|---|
| gaussian | equal_weight | 95.00% | 1508 | 80 | 5.31% | 5.00% |
| gaussian | equal_weight | 99.00% | 1508 | 31 | 2.06% | 1.00% |
| gaussian | fixed_60_20_20 | 95.00% | 1508 | 81 | 5.37% | 5.00% |
| gaussian | fixed_60_20_20 | 99.00% | 1508 | 36 | 2.39% | 1.00% |
| gaussian | inverse_volatility | 95.00% | 1508 | 84 | 5.57% | 5.00% |
| gaussian | inverse_volatility | 99.00% | 1508 | 33 | 2.19% | 1.00% |
| gaussian | spy_buy_hold | 95.00% | 1508 | 82 | 5.44% | 5.00% |
| gaussian | spy_buy_hold | 99.00% | 1508 | 46 | 3.05% | 1.00% |
| historical_bootstrap | equal_weight | 95.00% | 1508 | 79 | 5.24% | 5.00% |
| historical_bootstrap | equal_weight | 99.00% | 1508 | 21 | 1.39% | 1.00% |
| historical_bootstrap | fixed_60_20_20 | 95.00% | 1508 | 85 | 5.64% | 5.00% |
| historical_bootstrap | fixed_60_20_20 | 99.00% | 1508 | 24 | 1.59% | 1.00% |
| historical_bootstrap | inverse_volatility | 95.00% | 1508 | 73 | 4.84% | 5.00% |
| historical_bootstrap | inverse_volatility | 99.00% | 1508 | 25 | 1.66% | 1.00% |
| historical_bootstrap | spy_buy_hold | 95.00% | 1508 | 79 | 5.24% | 5.00% |
| historical_bootstrap | spy_buy_hold | 99.00% | 1508 | 29 | 1.92% | 1.00% |

Daily risk forecasts use only the preceding 252 returns and the holdings known at the previous close. Breaches compare simulated one-session loss quantiles with realized gross portfolio losses, excluding transaction costs. Historical performance ratios use net returns after costs. At one session, block bootstrap becomes joint-row historical resampling. The calibration CSV provides descriptive 95% moving-block bootstrap intervals (20-session blocks,1000 replicates); these are not a guarantee of future coverage or a multiple-testing-adjusted hypothesis test.

## Stress scenarios: fixed 60/20/20

| scenario | loss_probability | var_95_dollars | es_95_dollars |
|---|---|---|---|
| base | 0.02% | -11715.294 | -8735.435 |
| volatility_x 1.5 | 1.56% | -5140.090 | -934.844 |
| volatility_x 2.0 | 5.98% | 1245.279 | 6408.534 |
| correlation_mix_0.25 | 0.40% | -8530.649 | -4877.552 |
| correlation_mix_0.5 | 1.23% | -6208.236 | -2054.332 |

## Interpretation and limitations

Compare baseline and risk-based results without choosing a winner solely from the final test. Higher realized return can accompany greater drawdown or turnover. A VaR breach rate above its nominal 1% or 5% level can indicate underestimated tail risk, but uncertainty and temporal dependence must be considered. A realized one-year outcome falling inside a simulation band does not validate the full model.

These are retrospective, nominal USD, pre-tax research results for three selected surviving ETFs. Adjusted closes are a total-return proxy with reinvested distributions; distributions are not added twice. Orders are simplified close executions, with a full-session delay after month-end signals; intraday spreads, market impact, taxes and actual dividend cash timing are not modelled. No leverage or shorting is used.

Gaussian draws assume time-independent return vectors with estimated means/covariances; impossible asset losses are rejected rather than clipped. The moving-block bootstrap can only resample regimes present in its 252-session fitting window and retains dependence only within sampled blocks. Forecast means, volatility and correlations can change out of sample. Equity simulation bands are pointwise and are not simultaneous path confidence bands. Tail estimates have Monte Carlo sampling error.

Sharpe uses daily excess returns over the aligned French RF series and sqrt(252) annualization; Sortino uses the same daily RF downside target and includes all sessions in downside deviation. The ratios are descriptive conventions, not statistical significance tests. Historical ETF and risk-free series can be revised; the manifest fixes the snapshot used here.

## Reproduction

See README.md and frozen_design.json. CSV files contain complete results and timestamps. Charts: backtest.png, simulation.png and risk_calibration.png.