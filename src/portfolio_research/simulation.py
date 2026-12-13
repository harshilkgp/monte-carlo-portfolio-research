"""Joint Gaussian/block-bootstrap scenarios and historical risk calibration."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .backtest import POLICIES, month_ends, rebalance, target_weights
from .metrics import tail_summary


def fit_gaussian(history, shrinkage):
    history = np.asarray(history)
    mean = history.mean(axis=0)
    covariance = np.cov(history, rowvar=False, ddof=1)
    covariance = (1 - shrinkage) * covariance + shrinkage * np.diag(np.diag(covariance))
    if not np.isfinite(covariance).all() or np.linalg.eigvalsh(covariance).min() < -1e-12:
        raise ValueError("Invalid covariance matrix")
    return mean, covariance


def moving_block_indices(length, horizon, scenarios, block, rng):
    if not 1 <= block <= length:
        raise ValueError("Block length must fit in historical window")
    count = (horizon + block - 1) // block
    starts = rng.integers(0, length - block + 1, size=(scenarios, count))
    indices = starts[..., None] + np.arange(block)
    return indices.reshape(scenarios, -1)[:, :horizon]


def draw_paths(history, method, scenarios, horizon, seed, config, vol_scale=1.0, correlation_mix=0.0):
    rng = np.random.default_rng(seed)
    if method == "gaussian":
        mean, covariance = fit_gaussian(history, config["covariance_shrinkage"])
        sd = np.sqrt(np.diag(covariance))
        correlation = covariance / np.outer(sd, sd)
        correlation = (1 - correlation_mix) * correlation + correlation_mix * np.ones_like(correlation)
        covariance = correlation * np.outer(sd * vol_scale, sd * vol_scale)
        result = rng.multivariate_normal(mean, covariance, size=(scenarios, horizon), check_valid="raise")
    elif method == "block_bootstrap":
        indices = moving_block_indices(len(history), horizon, scenarios, config["bootstrap_block"], rng)
        # One shared index per simulated session preserves the entire asset vector.
        result = history[indices]
    else:
        raise ValueError(method)
    if not np.isfinite(result).all() or np.any(result <= -1):
        raise ValueError("Model produced an invalid asset return; do not clip or hide it")
    return result


def evolve_paths(draws, history, dates, policy, config, cost_bps):
    """Rebalance scenarios on the same calendar/timing convention as the backtest."""
    n, horizon, assets = draws.shape
    w = np.broadcast_to(target_weights(history[:-1], policy, config), (n, assets)).copy()
    wealth, _, _ = rebalance(np.full(n, config["initial_capital"], dtype=float), np.zeros_like(w), w, cost_bps / 10000)
    paths = np.empty((n, horizon + 1))
    paths[:, 0] = config["initial_capital"]
    pending = None
    ends = month_ends(dates)
    lookback = config["lookback"]
    history = history[-lookback:]
    total = np.broadcast_to(history.sum(axis=0), (n, assets)).copy()
    square = np.broadcast_to((history ** 2).sum(axis=0), (n, assets)).copy()
    for t in range(horizon):
        r = draws[:, t, :]
        growth = np.sum(w * (1 + r), axis=1)
        wealth *= growth
        w = w * (1 + r) / growth[:, None]
        if pending is not None:
            wealth, _, _ = rebalance(wealth, w, pending, cost_bps / 10000)
            w = pending
            pending = None
        paths[:, t + 1] = wealth
        outgoing = history[t] if t < lookback else draws[:, t - lookback, :]
        total += r - outgoing
        square += r * r - outgoing * outgoing
        if ends[t] and policy != "spy_buy_hold":
            if policy == "inverse_volatility":
                variance = (square - total * total / lookback) / (lookback - 1)
                if np.any(variance <= 0):
                    raise ValueError("Nonpositive simulated rolling variance")
                pending = 1 / np.sqrt(variance)
                pending /= pending.sum(axis=1, keepdims=True)
            else:
                pending = np.broadcast_to(target_weights(history, policy, config), (n, assets)).copy()
    return paths


def annual_experiment(returns, primary_results, config):
    first = next(iter(primary_results.values()))["frame"].index[0]
    before = returns.loc[returns.index < first].tail(config["lookback"] + 1).to_numpy()
    if len(before) < config["lookback"] + 1:
        raise ValueError("Missing simulation initialization history")
    dates = next(iter(primary_results.values()))["frame"].index[:config["horizon"]]
    tables = []
    samples = {}
    for mi, method in enumerate(("gaussian", "block_bootstrap")):
        print(f"Simulating {config['simulations']:,} {method} paths...", flush=True)
        draws = draw_paths(before[-config["lookback"]:], method, config["simulations"], len(dates), config["seed"] + mi, config)
        for policy in POLICIES:
            paths = evolve_paths(draws, before, dates, policy, config, config["primary_cost_bps"])
            drawdowns = np.min(paths / np.maximum.accumulate(paths, axis=1) - 1, axis=1)
            actual = primary_results[policy]["frame"]["nav"].iloc[len(dates) - 1]
            tables.append({"method": method, "policy": policy, **tail_summary(paths[:, -1], config["initial_capital"]),
                           "median_max_drawdown": float(np.median(drawdowns)),
                           "drawdown_5th_percentile": float(np.quantile(drawdowns, 0.05)),
                           "actual_ending_nav": float(actual),
                           "actual_terminal_percentile": float(np.mean(paths[:, -1] <= actual)),
                           "forecast_asof": str(returns.index[returns.index < first][-1].date()),
                           "horizon_end": str(dates[-1].date())})
            samples[f"{method}__{policy}"] = {
                "paths": paths[:100].copy(), "terminal": paths[:, -1].copy(),
                "bands": np.quantile(paths, [0.05, 0.5, 0.95], axis=0),
            }
    return pd.DataFrame(tables), samples


def daily_risk_forecasts(returns, results, config):
    dates = next(iter(results.values()))["frame"].index
    values = returns.to_numpy()
    positions = returns.index.get_indexer(dates)
    records = []
    for count, (date, ix) in enumerate(zip(dates, positions)):
        history = values[ix - config["lookback"]:ix]
        weights = np.column_stack([results[p]["weights_before"].loc[date].to_numpy() for p in POLICIES])
        rng = np.random.default_rng(np.random.SeedSequence([config["seed"], int(date.strftime("%Y%m%d"))]))
        mean, cov = fit_gaussian(history, config["covariance_shrinkage"])
        gaussian = rng.multivariate_normal(mean, cov, size=config["simulations"], check_valid="raise")
        # At a one-session horizon, block bootstrap reduces to joint-row resampling.
        empirical = history[rng.integers(0, len(history), size=config["simulations"])]
        for method, asset_draws in (("gaussian", gaussian), ("historical_bootstrap", empirical)):
            losses = -(asset_draws @ weights)
            for j, policy in enumerate(POLICIES):
                realized = -float(results[policy]["frame"].loc[date, "gross_return"])
                for confidence in config["confidence_levels"]:
                    var = float(np.quantile(losses[:, j], confidence))
                    es = float(losses[:, j][losses[:, j] >= var].mean())
                    records.append({"date": str(date.date()), "fit_end": str(returns.index[ix - 1].date()),
                                    "method": method, "policy": policy, "confidence": confidence,
                                    "var_fraction": var, "expected_shortfall_fraction": es,
                                    "realized_gross_loss": realized, "breach": int(realized > var)})
        if count % 250 == 0:
            print(f"Risk forecasts: {count + 1}/{len(dates)} sessions", flush=True)
    frame = pd.DataFrame(records)
    summaries = []
    for (method, policy, confidence), group in frame.groupby(["method", "policy", "confidence"], sort=True):
        flags = group["breach"].to_numpy()
        rng = np.random.default_rng(config["seed"])
        indices = moving_block_indices(len(flags), len(flags), 1000, min(20, len(flags)), rng)
        interval = np.quantile(flags[indices].mean(axis=1), [0.025, 0.975])
        summaries.append({"method": method, "policy": policy, "confidence": confidence,
                          "observations": len(flags), "breaches": int(flags.sum()), "breach_rate": float(flags.mean()),
                          "nominal_breach_rate": 1 - confidence,
                          "breach_rate_block_ci_low": float(interval[0]), "breach_rate_block_ci_high": float(interval[1])})
    return frame, pd.DataFrame(summaries)


def stress_experiment(returns, results, config):
    dates = next(iter(results.values()))["frame"].index[:config["horizon"]]
    first = dates[0]
    history = returns.loc[returns.index < first].tail(config["lookback"] + 1).to_numpy()
    conditions = [("base", 1.0, 0.0)]
    conditions += [(f"volatility_x{x}", x, 0.0) for x in config["volatility_stresses"]]
    conditions += [(f"correlation_mix_{x}", 1.0, x) for x in config["correlation_stresses"]]
    records = []
    for name, scale, mix in conditions:
        draws = draw_paths(history[-config["lookback"]:], "gaussian", config["simulations"], len(dates), config["seed"], config, scale, mix)
        paths = evolve_paths(draws, history, dates, "fixed_60_20_20", config, config["primary_cost_bps"])
        records.append({"scenario": name, "volatility_multiplier": scale, "correlation_mix": mix,
                        **tail_summary(paths[:, -1], config["initial_capital"])})
    return pd.DataFrame(records)
