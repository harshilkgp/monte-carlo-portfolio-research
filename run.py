"""Run data acquisition, checks, development and a frozen final evaluation."""
from __future__ import annotations

import os
for _key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[_key] = "1"
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
import numpy as np
import pandas as pd

from portfolio_research.backtest import POLICIES, backtest
from portfolio_research.data import load_data, prepare_data, sha256
from portfolio_research.metrics import performance
from portfolio_research.report import write_report
from portfolio_research.simulation import annual_experiment, daily_risk_forecasts, stress_experiment


def source_hashes():
    files = [ROOT / "config.json", ROOT / "run.py"] + sorted((ROOT / "src").rglob("*.py"))
    return {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in files}


def check():
    suite = unittest.TestLoader().discover(str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise RuntimeError("Research checks failed")
    return {"tests": result.testsRun, "failures": len(result.failures), "errors": len(result.errors)}


def evaluate(phase, config, returns, rf, manifest):
    output = ROOT / "results" / phase
    output.mkdir(parents=True, exist_ok=True)
    print(f"Starting {phase} evaluation...", flush=True)
    start, end = config[phase]
    records = []
    primary = {}
    for cost in sorted(set([0] + config["cost_bps"])):
        for policy in POLICIES:
            result = backtest(returns, policy, config, start, end, cost)
            records.append(performance(result, rf, config["initial_capital"]))
            if cost == config["primary_cost_bps"]:
                primary[policy] = result
                result["frame"].to_csv(output / f"{policy}_daily.csv", float_format="%.17g")
                result["weights_before"].to_csv(output / f"{policy}_weights.csv", float_format="%.17g")
                result["decisions"].to_csv(output / f"{policy}_decisions.csv", index=False)
    metrics = pd.DataFrame(records)
    metrics.to_csv(output / "metrics.csv", index=False)
    annual, samples = annual_experiment(returns, primary, config)
    annual.to_csv(output / "annual_simulation.csv", index=False)
    np.savez_compressed(output / "simulation_samples.npz", **{f"{name}__{kind}": array for name, data in samples.items() for kind, array in data.items()})
    forecasts, calibration = daily_risk_forecasts(returns, primary, config)
    forecasts.to_csv(output / "daily_risk_forecasts.csv", index=False, float_format="%.17g")
    calibration.to_csv(output / "risk_calibration.csv", index=False)
    stress = stress_experiment(returns, primary, config)
    stress.to_csv(output / "stress.csv", index=False)
    write_report(output, phase, config, metrics, primary, annual, samples, calibration, stress, manifest)
    summary = {
        "completed_utc": datetime.now(timezone.utc).isoformat(), "phase": phase,
        "sources": source_hashes(), "data_manifest_sha256": sha256(ROOT / "data" / "manifest.json"),
        "primary_cost_results": json.loads(metrics.loc[metrics["cost_bps"] == config["primary_cost_bps"]].to_json(orient="records")),
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved {output / 'REPORT.md'}", flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["data", "test", "development", "final", "all"])
    parser.add_argument("--refresh-data", action="store_true", help="Explicitly replace the public-data snapshot")
    args = parser.parse_args()
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    if args.command == "test":
        print(check())
        return
    manifest = prepare_data(ROOT, config, refresh=args.refresh_data)
    if args.command == "data":
        print(json.dumps(manifest, indent=2))
        return
    checked = check()
    returns, rf = load_data(ROOT, config)
    if args.command in ("development", "all"):
        summary = evaluate("development", config, returns, rf, manifest)
        frozen = {
            "frozen_before_final_utc": datetime.now(timezone.utc).isoformat(),
            "source_hashes": source_hashes(), "data_manifest_sha256": sha256(ROOT / "data" / "manifest.json"),
            "checks": checked, "development_summary_sha256": sha256(ROOT / "results" / "development" / "summary.json"),
            "selection": "Prespecified rules and parameters retained; no search for the highest development Sharpe",
            "development_completed_utc": summary["completed_utc"],
        }
        (ROOT / "frozen_design.json").write_text(json.dumps(frozen, indent=2), encoding="utf-8")
    if args.command in ("final", "all"):
        freeze = ROOT / "frozen_design.json"
        if not freeze.exists():
            raise RuntimeError("Run development first to freeze the procedure before final evaluation")
        design = json.loads(freeze.read_text(encoding="utf-8"))
        if design["source_hashes"] != source_hashes() or design["data_manifest_sha256"] != sha256(ROOT / "data" / "manifest.json"):
            raise RuntimeError("Code/config/data changed after the design freeze; do not silently retune a final test")
        evaluate("final", config, returns, rf, manifest)


if __name__ == "__main__":
    main()
