# First-run research findings

## What was evaluated

Historical daily adjusted prices for SPY, TLT and GLD were combined with daily French RF. The snapshot contains 5,031 sessions from 2006-01-03 to 2025-12-31. Development used 2015-2019; final evaluation used 2020-2025. The four allocation rules and parameters were fixed before the final run. The final period contains 1,508 daily returns.

Primary transaction costs are 5 basis points per actual traded notional. All figures below are descriptive results of this specific retrospective experiment.

| Portfolio | CAGR after costs | Sharpe | Maximum drawdown magnitude |
|---|---:|---:|---:|
| SPY buy-and-hold |15.02%|0.642|33.72%|
| Equal-weight SPY/TLT/GLD |9.99%|0.659|22.96%|
| Fixed 60/20/20 |12.21%|0.720|22.94%|
| Inverse volatility |9.22%|0.599|22.87%|

## Interpretation

SPY buy-and-hold generated the highest realized return in this comparison but also the largest drawdown. Fixed 60/20/20 had the highest measured Sharpe among the four prespecified rules. Inverse volatility had a slightly smaller maximum drawdown than the other diversified portfolios but a lower return and Sharpe. This experiment does not support an assertion that a more adaptive risk-based allocation necessarily beats a fixed allocation.

The Sharpe differences have not been established as statistically significant, and these outcomes do not predict future superiority. Do not select new parameters to improve these already inspected test results.

## Tail risk was underestimated

For fixed 60/20/20, one-session 99% VaR was breached:

- Gaussian model:36 of 1,508 sessions, **2.39%**, versus a nominal 1% breach rate.
- Joint historical bootstrap:24 of 1,508 sessions, **1.59%**, versus a nominal 1% breach rate.

At 95% VaR, the Gaussian breach rate was 5.37% and bootstrap 5.64%, versus a nominal 5%. The complete calibration table includes other portfolios and descriptive block-bootstrap intervals. The rates above are not an adjusted statistical hypothesis test, and clustered market conditions affect their interpretation.

The separate annual projection fitted the 252 sessions available through 2019-12-31. Both models assigned a loss probability of 0.02% to the diversified portfolio's terminal value after 252 sessions. The realized terminal value through 2020-12-30 was positive, but the realized path fell far below the pointwise simulation bands during the initial pandemic drawdown. Finishing the year with a gain did not mean the models captured interim crash risk.

This is a useful negative finding: simulations can look precise while reflecting an unrepresentative historical fitting window. A positive terminal return and a value inside the terminal distribution do not establish that the path risks or tail assumptions were reliable.

## Evidence and limits

Read `docs/results/final/REPORT.md` and the underlying CSV files. The implementation passed 15 checks, including independent historical/scenario accounting replay, hand-calculated costs, delayed execution and future-data invariance. No live execution, market impact, taxation, shorting or mean-reversion strategy was evaluated. Results use a selected surviving ETF universe and a frozen but retrospectively downloaded data snapshot.

No resume claim is automatically created by this report. You should be able to explain the code, assumptions, figures and failures before presenting the project as your own research work.
