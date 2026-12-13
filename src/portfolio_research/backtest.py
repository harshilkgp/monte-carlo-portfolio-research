"""Self-financing, long-only accounting with next-session-close execution."""
from __future__ import annotations

import numpy as np
import pandas as pd

POLICIES = ("spy_buy_hold", "equal_weight", "fixed_60_20_20", "inverse_volatility")


def target_weights(history: np.ndarray, policy: str, config: dict) -> np.ndarray:
    n = len(config["tickers"])
    if policy == "spy_buy_hold":
        result = np.zeros(n)
        result[config["tickers"].index("SPY")] = 1.0
    elif policy == "equal_weight":
        result = np.full(n, 1 / n)
    elif policy == "fixed_60_20_20":
        result = np.asarray(config["fixed_weights"], dtype=float)
    elif policy == "inverse_volatility":
        window = history[-config["lookback"]:]
        if len(window) < config["lookback"]:
            raise ValueError("Insufficient trailing history for inverse-volatility weights")
        vol = np.std(window, axis=0, ddof=1)
        if not np.isfinite(vol).all() or (vol <= 0).any():
            raise ValueError("Inverse-volatility allocation requires positive finite volatility")
        result = 1 / vol
        result /= result.sum()
    else:
        raise ValueError(f"Unknown portfolio policy: {policy}")
    if (result < 0).any() or not np.isclose(result.sum(), 1):
        raise ValueError("Target weights must be nonnegative and sum to one")
    return result


def rebalance(wealth, current_weights, target, cost_rate):
    """Solve fee=c*sum(abs((wealth-fee)*target-existing_holdings)).

    Broadcasting supports one historical portfolio or many simulated paths.
    Initial current_weights=0 means an all-cash account before the first purchase.
    """
    if not 0 <= cost_rate < 0.01:
        raise ValueError("This research model expects transaction costs below1%")
    wealth = np.asarray(wealth)
    holdings = wealth[..., None] * current_weights
    fee = np.zeros_like(wealth, dtype=float)
    for _ in range(12):
        traded = np.abs((wealth - fee)[..., None] * target - holdings).sum(axis=-1)
        fee = cost_rate * traded
    traded = np.abs((wealth - fee)[..., None] * target - holdings).sum(axis=-1)
    if not np.allclose(fee, cost_rate * traded, atol=1e-8, rtol=1e-10):
        raise ArithmeticError("Self-financing cost calculation did not converge")
    return wealth - fee, fee, traded / wealth


def month_ends(index: pd.DatetimeIndex) -> np.ndarray:
    flags = np.zeros(len(index), dtype=bool)
    if len(index) > 1:
        flags[:-1] = index[:-1].to_period("M") != index[1:].to_period("M")
    return flags


def backtest(returns: pd.DataFrame, policy: str, config: dict, start: str, end: str, cost_bps: float) -> dict:
    selected = returns.loc[start:end]
    if selected.empty:
        raise ValueError("No returns in requested evaluation period")
    positions = returns.index.get_indexer(selected.index)
    if positions[0] < config["lookback"] + 1:
        raise ValueError("Need a full lookback plus one execution-lag day before evaluation")
    values = returns.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= -1).any():
        raise ValueError("Invalid simple returns")
    c = cost_bps / 10000
    # Initial instruction uses data through two sessions before the first return.
    # It is filled at the immediately preceding close; hence no same-close lookahead.
    w = target_weights(values[:positions[0] - 1], policy, config)
    wealth, initial_fee, initial_turnover = rebalance(config["initial_capital"], np.zeros_like(w), w, c)
    wealth = float(wealth)
    previous_nav = config["initial_capital"]
    pending = None
    records = []
    before = []
    decisions = []
    end_flags = month_ends(selected.index)
    for j, (date, ix) in enumerate(zip(selected.index, positions)):
        before.append(w.copy())
        gross_return = float(w @ values[ix])
        growth = 1 + gross_return
        wealth *= growth
        w = w * (1 + values[ix]) / growth
        fees = float(initial_fee) if j == 0 else 0.0
        turnover = float(initial_turnover) if j == 0 else 0.0
        if pending is not None:
            wealth, fee, traded = rebalance(wealth, w, pending, c)
            wealth = float(wealth)
            w = pending
            fees += float(fee)
            turnover += float(traded)
            pending = None
        records.append((wealth, wealth / previous_nav - 1, gross_return, turnover, fees))
        previous_nav = wealth
        if end_flags[j] and policy != "spy_buy_hold":
            pending = target_weights(values[:ix + 1], policy, config)
            decisions.append({"signal_date": str(date.date()), "execution_date": str(selected.index[j + 1].date()),
                              **dict(zip(config["tickers"], pending.tolist()))})
    frame = pd.DataFrame(records, index=selected.index, columns=["nav", "net_return", "gross_return", "turnover", "cost_dollars"])
    return {"policy": policy, "cost_bps": cost_bps, "frame": frame,
            "weights_before": pd.DataFrame(before, index=selected.index, columns=config["tickers"]),
            "decisions": pd.DataFrame(decisions)}
