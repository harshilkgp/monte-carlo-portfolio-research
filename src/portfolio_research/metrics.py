"""Explicit daily-excess-return conventions and initial-capital drawdowns."""
import numpy as np
import pandas as pd


def max_drawdown(nav, initial):
    nav = np.asarray(nav, dtype=float)
    all_values = np.concatenate(([initial], nav))
    return float(np.min(all_values / np.maximum.accumulate(all_values) - 1))


def performance(result: dict, risk_free: pd.Series, initial: float) -> dict:
    f = result["frame"]
    rf = risk_free.reindex(f.index)
    if rf.isna().any():
        raise ValueError("Risk-free return alignment failed")
    r = f["net_return"].to_numpy()
    excess = r - rf.to_numpy()
    sigma = float(np.std(excess, ddof=1))
    # Downside target is the aligned daily RF; denominator includes all days.
    downside = float(np.sqrt(np.mean(np.minimum(excess, 0) ** 2)))
    years = len(r) / 252
    return {
        "policy": result["policy"], "cost_bps": result["cost_bps"], "sessions": len(r),
        "total_return": float(f["nav"].iloc[-1] / initial - 1),
        "cagr": float((f["nav"].iloc[-1] / initial) ** (1 / years) - 1),
        "annualized_volatility": float(np.std(r, ddof=1) * np.sqrt(252)),
        "sharpe": float(np.mean(excess) / sigma * np.sqrt(252)) if sigma > 1e-12 else None,
        "sortino": float(np.mean(excess) / downside * np.sqrt(252)) if downside > 1e-12 else None,
        "max_drawdown": max_drawdown(f["nav"], initial),
        "annualized_traded_notional": float(f["turnover"].sum() / years),
        "transaction_cost_dollars": float(f["cost_dollars"].sum()),
        "ending_nav": float(f["nav"].iloc[-1]),
    }


def tail_summary(terminal, initial):
    losses = initial - np.asarray(terminal)
    out = {"mean_ending_nav": float(np.mean(terminal)), "median_ending_nav": float(np.median(terminal)),
           "loss_probability": float(np.mean(losses > 0))}
    for confidence in (0.95, 0.99):
        q = float(np.quantile(losses, confidence))
        out[f"var_{int(confidence * 100)}_dollars"] = q
        out[f"es_{int(confidence * 100)}_dollars"] = float(losses[losses >= q].mean())
    return out
