# Monte Carlo Portfolio Risk and Backtesting

[![Checks](https://github.com/harshilkgp/monte-carlo-portfolio-research/actions/workflows/checks.yml/badge.svg)](https://github.com/harshilkgp/monte-carlo-portfolio-research/actions/workflows/checks.yml)

A reproducible Python study of portfolio allocation, transaction costs and the calibration of simulated loss forecasts for **SPY, TLT and GLD**.

**Research question:** How do allocation rules and simulation assumptions affect realized performance and the reliability of risk estimates?

![Historical portfolio performance](docs/results/final/backtest.png)

## Experiment

- Compare SPY buy-and-hold, equal weight, fixed 60/20/20 and inverse-volatility portfolios using daily adjusted prices and the French daily risk-free rate.
- Separate 2015–2019 development from a 2020–2025 final evaluation; record source and data hashes before the original final run.
- Execute month-end decisions at the following session's close, allow weights to drift, and charge costs on actual traded notional with self-financing accounting.
- Compare 10,000 correlated Gaussian and joint block-bootstrap scenarios, stress volatility/correlation assumptions, and calibrate rolling one-day VaR forecasts.

## Selected findings

Historical 2020–2025 results below use **5 bps per traded notional**, including initial purchases. Sharpe uses daily excess returns and annualization; these are retrospective research results.

| Portfolio | CAGR | Sharpe | Maximum drawdown |
|---|---:|---:|---:|
| SPY buy-and-hold | 15.02% | 0.642 | 33.72% |
| Equal weight | 9.99% | 0.659 | 22.96% |
| Fixed 60/20/20 | 12.21% | 0.720 | 22.94% |
| Inverse volatility | 9.22% | 0.599 | 22.87% |

The fixed portfolio's Gaussian 99% one-day VaR was breached **36/1,508 times (2.39%)**, versus 24/1,508 (1.59%) for the bootstrap. Both exceeded the nominal 1% rate: the main finding is tail-risk miscalibration, not a reliable trading signal. See [findings](FINDINGS.md), the [full final report](docs/results/final/REPORT.md), and [risk-calibration chart](docs/results/final/risk_calibration.png).

## Quick start

Python 3.12 is recommended. Activate a virtual environment using the command for your operating system, then:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py test
python run.py all
```

Tests use synthetic inputs and do not require market-data downloads. `all` acquires data, runs checks, evaluates development, records a design freeze, and evaluates the final period. The first full run requires network access and can take several minutes. Generated data and results stay outside Git.

## Data and provenance

Raw Yahoo Finance prices and French factor files are **not redistributed**. The data module downloads them from their original providers; consult the provider terms before use. The historical snapshot contained 5,031 aligned daily observations from 2006-01-03 through 2025-12-31. [Data manifest](docs/data_manifest.json) and `frozen_design.json` record the original acquisition and freeze. Later downloads can differ because providers revise adjusted histories.

The supplied reports are the original saved results, not a claim that a fresh provider download will reproduce every digit. `requirements-lock.txt` records the direct versions used then; it is not a complete transitive lock. `requirements.txt` gives the supported minimum versions.

Running `all` creates a new freeze for the current acquisition. Repeatedly tuning against the already inspected final period does not make it an untouched test. Document future changes as new experiments and use new evaluation periods where possible.

## Code map

| Path | Purpose |
|---|---|
| `src/portfolio_research/data.py` | Data acquisition, alignment and snapshot hashes |
| `src/portfolio_research/backtest.py` | Lagged execution, weight drift and transaction costs |
| `src/portfolio_research/metrics.py` | Sharpe, Sortino, drawdown and loss metrics |
| `src/portfolio_research/simulation.py` | Gaussian paths, bootstrap, risk calibration and stress tests |
| `tests/test_research.py` | Accounting, causality and simulation checks |
| `docs/results/` | Aggregate tables, reports and figures from the saved experiment |

The annual scenario forecast starts at 2019-12-31 and covers the first 252 final-test sessions. It is a retrospective forecast. Daily VaR calibration targets gross returns, excluding execution costs; historical portfolio performance is net of costs. Mean reversion and machine-learning forecasting are not implemented.
