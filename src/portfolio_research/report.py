"""Save inspectable CSV tables, charts and a concise research report."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def _table(frame, columns, percent=()):
    rows = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for _, row in frame.iterrows():
        values = []
        for name in columns:
            v = row[name]
            if name in percent:
                values.append(f"{v:.2%}")
            elif isinstance(v, (float, np.floating)):
                values.append(f"{v:.3f}")
            else:
                values.append(str(v))
        rows.append("| " + " | ".join(values) + " |")
    return "\n".join(rows)


def write_report(output: Path, phase, config, metrics, results, annual, samples, calibration, stress, manifest):
    fig, axes = plt.subplots(2, 1, figsize=(11, 7.5), sharex=True, layout="constrained")
    for name, result in results.items():
        nav = result["frame"]["nav"]
        axes[0].plot(nav.index, nav, label=name)
        peak = np.maximum.accumulate(np.r_[config["initial_capital"], nav.to_numpy()])[1:]
        axes[1].plot(nav.index, nav.to_numpy() / peak - 1, label=name)
    axes[0].set(ylabel="Portfolio value (USD)", title=f"{phase.title()} historical backtest, {config['primary_cost_bps']} bps per traded notional")
    axes[0].legend(fontsize=8)
    axes[1].set(ylabel="Drawdown", xlabel="Date")
    axes[1].yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    fig.savefig(output / "backtest.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), layout="constrained")
    for method, color in (("gaussian", "#2563eb"), ("block_bootstrap", "#d97706")):
        data = samples[f"{method}__fixed_60_20_20"]
        x = np.arange(data["bands"].shape[1])
        axes[0].plot(x, data["bands"][1], color=color, label=method)
        axes[0].fill_between(x, data["bands"][0], data["bands"][2], color=color, alpha=0.15)
        axes[1].hist(data["terminal"], bins=55, alpha=0.4, color=color, label=method, density=True)
    actual_nav = results["fixed_60_20_20"]["frame"]["nav"].iloc[:config["horizon"]].to_numpy()
    axes[0].plot(np.arange(len(actual_nav) + 1), np.r_[config["initial_capital"], actual_nav], color="black", label="realized held-out path")
    axes[0].set(title="60/20/20: pointwise 5th-95th percentiles", xlabel="Forecast trading session", ylabel="Portfolio value (USD)")
    axes[1].axvline(actual_nav[-1], color="black", linestyle="--", label="realized terminal NAV")
    axes[1].set(title="Distribution of simulated terminal NAV", xlabel="Terminal value (USD)", ylabel="Density")
    for ax in axes:
        ax.legend(fontsize=8)
    fig.savefig(output / "simulation.png", dpi=150)
    plt.close(fig)

    fixed = calibration.loc[calibration["policy"] == "fixed_60_20_20"]
    fig, ax = plt.subplots(figsize=(9, 4.6), layout="constrained")
    labels = [f"{r.method}\n{r.confidence:.0%} VaR" for r in fixed.itertuples()]
    x = np.arange(len(fixed))
    ax.bar(x, fixed["breach_rate"], color="#64748b", label="Realized breach rate")
    ax.scatter(x, fixed["nominal_breach_rate"], color="#dc2626", label="Nominal breach rate", zorder=3)
    ax.set_xticks(x, labels, fontsize=8)
    ax.set(ylabel="Fraction of sessions", title="One-session gross-loss VaR calibration: fixed 60/20/20")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    ax.legend()
    fig.savefig(output / "risk_calibration.png", dpi=150)
    plt.close(fig)

    primary = metrics.loc[metrics["cost_bps"] == config["primary_cost_bps"]]
    begin, end = config[phase]
    lines = [f"# {phase.title()} research results", f"Evaluation: {begin} through {end}. Dataset: {manifest['first_return']} through {manifest['last_return']}, {manifest['rows']:,} daily returns.",
             "## Historical results after transaction costs",
             _table(primary, ["policy", "cagr", "annualized_volatility", "sharpe", "sortino", "max_drawdown", "annualized_traded_notional"],
                    ("cagr", "annualized_volatility", "max_drawdown")),
             "Primary costs are5basis points per unit of actual traded notional; metrics.csv includes0,1,5 and10bps. Turnover is total absolute traded notional / pre-trade NAV, annualized; it is not divided by2. Initial purchases are charged, and ending holdings are marked to market without forced liquidation.",
             "## Monte Carlo comparison",
             f"{config['simulations']:,} scenarios per model and portfolio, each spanning {config['horizon']} trading sessions. Forecast origin: {annual.iloc[0]['forecast_asof']}; horizon end: {annual.iloc[0]['horizon_end']}. This is a retrospective forecast from the start of the evaluation period, not a forecast made today.",
             _table(annual, ["method", "policy", "loss_probability", "var_95_dollars", "es_95_dollars", "actual_terminal_percentile"], ("loss_probability", "actual_terminal_percentile")),
             "One-year VaR/ES here are signed dollar losses relative to initial capital. A negative VaR denotes a modelled gain at that quantile. Simulation portfolio accounting uses the historical calendar, next-session-close execution, drifting weights and the same cost rule; inverse-volatility weights update from each scenario's own past returns.",
             "## Daily risk calibration",
             _table(calibration, ["method", "policy", "confidence", "observations", "breaches", "breach_rate", "nominal_breach_rate"], ("confidence", "breach_rate", "nominal_breach_rate")),
             "Daily risk forecasts use only the preceding252returns and the holdings known at the previous close. Breaches compare simulated one-session loss quantiles with realized gross portfolio losses, excluding transaction costs. Historical performance ratios use net returns after costs. At one session, block bootstrap becomes joint-row historical resampling. The calibration CSV provides descriptive95% moving-block bootstrap intervals (20-session blocks,1000replicates); these are not a guarantee of future coverage or a multiple-testing-adjusted hypothesis test.",
             "## Stress scenarios: fixed 60/20/20",
             _table(stress, ["scenario", "loss_probability", "var_95_dollars", "es_95_dollars"], ("loss_probability",)),
             "## Interpretation and limitations",
             "Compare baseline and risk-based results without choosing a winner solely from the final test. Higher realized return can accompany greater drawdown or turnover. A VaR breach rate above its nominal1% or5% level can indicate underestimated tail risk, but uncertainty and temporal dependence must be considered. A realized one-year outcome falling inside a simulation band does not validate the full model.",
             "These are retrospective, nominal USD, pre-tax research results for three selected surviving ETFs. Adjusted closes are a total-return proxy with reinvested distributions; distributions are not added twice. Orders are simplified close executions, with a full-session delay after month-end signals; intraday spreads, market impact, taxes and actual dividend cash timing are not modelled. No leverage or shorting is used.",
             "Gaussian draws assume time-independent return vectors with estimated means/covariances; impossible asset losses are rejected rather than clipped. The moving-block bootstrap can only resample regimes present in its252-session fitting window and retains dependence only within sampled blocks. Forecast means, volatility and correlations can change out of sample. Equity simulation bands are pointwise and are not simultaneous path confidence bands. Tail estimates have Monte Carlo sampling error.",
             "Sharpe uses daily excess returns over the aligned French RF series and sqrt(252) annualization; Sortino uses the same daily RF downside target and includes all sessions in downside deviation. The ratios are descriptive conventions, not statistical significance tests. Historical ETF and risk-free series can be revised; the manifest fixes the snapshot used here.",
             "## Reproduction", "See README.md and frozen_design.json. CSV files contain complete results and timestamps. Charts: backtest.png, simulation.png and risk_calibration.png."]
    (output / "REPORT.md").write_text("\n\n".join(lines), encoding="utf-8")
