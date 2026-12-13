import io
import json
from pathlib import Path
import sys
import unittest
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from portfolio_research.backtest import POLICIES, backtest, rebalance, target_weights
from portfolio_research.data import parse_french, validate_prices
from portfolio_research.metrics import max_drawdown, performance, tail_summary
from portfolio_research.simulation import draw_paths, evolve_paths, fit_gaussian, moving_block_indices


class ResearchChecks(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT / "config.json").read_text())
        self.config.update(lookback=20, initial_capital=100.0, simulations=1000)
        index = pd.bdate_range("2019-01-01", "2019-09-30")
        rng = np.random.default_rng(7)
        self.returns = pd.DataFrame(rng.normal([0.0005, 0.0001, 0.0002], [0.012, 0.007, 0.009], (len(index), 3)),
                                    index=index, columns=self.config["tickers"])

    def test_initial_purchase_fee_is_self_financing(self):
        wealth, fee, turnover = rebalance(100.0, np.zeros(3), np.array([0.6, 0.2, 0.2]), 0.001)
        self.assertAlmostEqual(float(wealth), 100 / 1.001, places=10)
        self.assertAlmostEqual(float(fee), float(wealth) * 0.001, places=10)
        self.assertAlmostEqual(float(turnover) * 100, float(wealth), places=10)

    def test_rebalance_fee_equals_actual_traded_notional(self):
        before = np.array([0.8, 0.1, 0.1])
        target = np.array([1 / 3] * 3)
        nav, fee, _ = rebalance(100.0, before, target, 0.001)
        traded = np.abs(float(nav) * target - 100 * before).sum()
        self.assertAlmostEqual(float(fee), 0.001 * traded, places=10)
        self.assertAlmostEqual(float(nav + fee), 100.0, places=10)

    def test_buy_hold_matches_hand_calculated_compounding(self):
        r = self.returns.copy()
        dates = r.loc["2019-04-01":"2019-04-02"].index
        r.loc[dates, "SPY"] = [0.01, -0.02]
        result = backtest(r, "spy_buy_hold", self.config, str(dates[0].date()), str(dates[-1].date()), 0)
        self.assertAlmostEqual(result["frame"]["nav"].iloc[-1], 100 * 1.01 * 0.98, places=10)

    def test_equal_weight_drifts_between_rebalances(self):
        r = self.returns.copy()
        r.loc["2019-04-01"] = [0.1, 0, 0]
        result = backtest(r, "equal_weight", self.config, "2019-04-01", "2019-04-02", 0)
        np.testing.assert_allclose(result["weights_before"].iloc[1], np.array([1.1, 1, 1]) / 3.1)

    def test_month_end_signal_executes_at_next_close(self):
        result = backtest(self.returns, "equal_weight", self.config, "2019-04-01", "2019-05-03", 0)
        decisions = result["decisions"]
        self.assertEqual(decisions.iloc[0]["signal_date"], "2019-04-30")
        self.assertEqual(decisions.iloc[0]["execution_date"], "2019-05-01")
        self.assertFalse(np.allclose(result["weights_before"].loc["2019-05-01"], 1 / 3))
        np.testing.assert_allclose(result["weights_before"].loc["2019-05-02"], np.full(3, 1 / 3))

    def test_future_data_cannot_change_earlier_decisions(self):
        changed = self.returns.copy()
        changed.loc[changed.index > "2019-06-03"] *= -4
        for policy in POLICIES:
            a = backtest(self.returns, policy, self.config, "2019-04-01", "2019-09-30", 5)
            b = backtest(changed, policy, self.config, "2019-04-01", "2019-09-30", 5)
            pd.testing.assert_frame_equal(a["frame"].loc[:"2019-06-03"], b["frame"].loc[:"2019-06-03"])
            pd.testing.assert_frame_equal(a["weights_before"].loc[:"2019-06-03"], b["weights_before"].loc[:"2019-06-03"])

    def test_inverse_volatility_reduces_weight_of_volatile_asset(self):
        h = np.tile([[-1, -2, -4], [1, 2, 4]], (10, 1)) * 0.01
        w = target_weights(h, "inverse_volatility", self.config)
        np.testing.assert_allclose(w, np.array([1, 0.5, 0.25]) / 1.75)

    def test_scenario_replay_matches_historical_accounting(self):
        dates = self.returns.loc["2019-04-01":"2019-09-30"].index
        hist = self.returns.loc[self.returns.index < dates[0]].tail(21).to_numpy()
        observed_path = self.returns.loc[dates].to_numpy()[None, :, :]
        for policy in POLICIES:
            result = backtest(self.returns, policy, self.config, "2019-04-01", "2019-09-30", 5)
            paths = evolve_paths(observed_path, hist, dates, policy, self.config, 5)
            np.testing.assert_allclose(paths[0, 1:], result["frame"]["nav"], rtol=1e-11, atol=1e-9)

    def test_drawdown_includes_loss_from_initial_capital(self):
        self.assertAlmostEqual(max_drawdown([90, 95], 100), -0.1)
        self.assertAlmostEqual(max_drawdown([110, 88], 100), -0.2)

    def test_zero_risk_denominators_are_not_finite_sharpe(self):
        dates = self.returns.index[:3]
        f = pd.DataFrame({"nav": 100.0, "net_return": 0.0, "turnover": 0.0, "cost_dollars": 0.0}, index=dates)
        result = {"frame": f, "policy": "test", "cost_bps": 0}
        report = performance(result, pd.Series(0.0, index=dates), 100.0)
        self.assertIsNone(report["sharpe"])
        self.assertIsNone(report["sortino"])

    def test_tail_loss_sign_and_expected_shortfall(self):
        report = tail_summary(np.array([80, 90, 100, 110]), 100)
        self.assertEqual(report["loss_probability"], 0.5)
        self.assertAlmostEqual(report["var_95_dollars"], 18.5)
        self.assertAlmostEqual(report["es_95_dollars"], 20)

    def test_risk_free_percentage_conversion(self):
        text = "Example\n,Mkt-RF,SMB,HML,RF\n20200102,0.2,0,0,0.01\n20200103,-0.1,0,0,0.02\n"
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as z:
            z.writestr("factors.csv", text)
        rf = parse_french(payload.getvalue())
        self.assertAlmostEqual(rf.iloc[0], 0.0001)

    def test_bad_price_rows_are_rejected(self):
        p = pd.DataFrame({"SPY": [1.0, np.nan]}, index=pd.bdate_range("2020-01-01", periods=2))
        with self.assertRaises(ValueError):
            validate_prices(p)

    def test_block_resampling_preserves_joint_asset_vectors(self):
        x = np.arange(60, dtype=float)
        history = np.column_stack((x, 2 * x, -x)) * 0.0001
        draws = draw_paths(history, "block_bootstrap", 50, 40, 42, self.config)
        np.testing.assert_allclose(draws[:, :, 1], 2 * draws[:, :, 0])
        np.testing.assert_allclose(draws[:, :, 2], -draws[:, :, 0])
        idx = moving_block_indices(60, 40, 50, 20, np.random.default_rng(42))
        np.testing.assert_array_equal(np.diff(idx[:, :20], axis=1), 1)

    def test_gaussian_draws_match_fitted_joint_moments(self):
        history = self.returns.to_numpy()
        mean, covariance = fit_gaussian(history, self.config["covariance_shrinkage"])
        draws = draw_paths(history, "gaussian", 100000, 1, 42, self.config)[:, 0, :]
        np.testing.assert_allclose(draws.mean(axis=0), mean, atol=0.00012)
        np.testing.assert_allclose(np.cov(draws, rowvar=False), covariance, atol=2e-6, rtol=0.06)


if __name__ == "__main__":
    unittest.main(verbosity=2)
