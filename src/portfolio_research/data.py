"""Acquire a fixed adjusted-price snapshot and a daily risk-free return series."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import io
import json
from pathlib import Path
import re
import urllib.request
import zipfile

import numpy as np
import pandas as pd

FRENCH_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_french(payload: bytes) -> pd.Series:
    """RF is a daily percentage return, not an annual yield."""
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        name = next(n for n in archive.namelist() if n.lower().endswith(".csv"))
        rows = csv.reader(io.StringIO(archive.read(name).decode("utf-8-sig")))
        rf_index = None
        observations = {}
        for row in rows:
            clean = [cell.strip() for cell in row]
            if "RF" in clean and any("Mkt" in x for x in clean):
                rf_index = clean.index("RF")
            elif clean and re.fullmatch(r"\d{8}", clean[0]):
                if rf_index is None:
                    raise ValueError("RF header not found before daily observations")
                date = pd.to_datetime(clean[0], format="%Y%m%d")
                if date in observations:
                    raise ValueError(f"Duplicate RF observation: {date}")
                observations[date] = float(clean[rf_index]) / 100.0
    if not observations:
        raise ValueError("No daily risk-free observations found")
    return pd.Series(observations, name="RF").sort_index().rename_axis("Date")


def validate_prices(prices: pd.DataFrame) -> None:
    if prices.empty or prices.index.has_duplicates or not prices.index.is_monotonic_increasing:
        raise ValueError("Prices must have unique, increasing dates and nonempty history")
    if prices.isna().any().any():
        missing = prices.index[prices.isna().any(axis=1)]
        raise ValueError(f"Missing asset prices on {missing[:8].tolist()}; investigate, do not fill")
    values = prices.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError("Nonfinite or nonpositive adjusted prices")


def load_data(root: Path, config: dict) -> tuple[pd.DataFrame, pd.Series]:
    manifest_path = root / "data" / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError("Run python run.py data first")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["tickers"] != config["tickers"]:
        raise ValueError("Frozen dataset ticker order differs from configuration")
    if manifest["start"] != config["start"] or manifest["end_exclusive"] != config["end_exclusive"]:
        raise ValueError("Frozen dataset dates differ from configuration; refresh explicitly")
    for name, expected in manifest["files"].items():
        if sha256(root / name) != expected:
            raise ValueError(f"Frozen data hash changed: {name}")
    frame = pd.read_csv(root / "data" / "processed" / "returns_and_rf.csv", index_col=0, parse_dates=True)
    return frame[config["tickers"]], frame["RF"]


def prepare_data(root: Path, config: dict, refresh: bool = False) -> dict:
    manifest_path = root / "data" / "manifest.json"
    if manifest_path.exists() and not refresh:
        load_data(root, config)
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    import yfinance as yf

    raw = root / "data" / "raw"
    processed = root / "data" / "processed"
    raw.mkdir(parents=True, exist_ok=True)
    processed.mkdir(parents=True, exist_ok=True)
    yf.set_tz_cache_location(str(root / "data" / "cache"))
    start = pd.Timestamp(config["start"])
    end = pd.Timestamp(config["end_exclusive"])
    print("Downloading adjusted SPY/TLT/GLD prices...", flush=True)
    frame = yf.download(
        config["tickers"], start=(start - pd.Timedelta(days=20)).strftime("%Y-%m-%d"),
        end=config["end_exclusive"], interval="1d", auto_adjust=True,
        actions=True, progress=False, threads=False, timeout=30,
    )
    if frame is None or frame.empty:
        raise RuntimeError("Yahoo Finance returned no data; retry later rather than substituting synthetic history")
    prices = frame["Close"].reindex(columns=config["tickers"]).sort_index()
    prices.index = pd.DatetimeIndex(prices.index).tz_localize(None).normalize()
    prices.index.name = "Date"
    validate_prices(prices)

    print("Downloading the Fama/French daily risk-free series...", flush=True)
    request = urllib.request.Request(FRENCH_URL, headers={"User-Agent": "PortfolioResearch/1.0"})
    with urllib.request.urlopen(request, timeout=45) as response:
        payload = response.read()
    rf = parse_french(payload)
    expected = rf.loc[(rf.index >= start) & (rf.index < end)].index
    actual = prices.loc[(prices.index >= start) & (prices.index < end)].index
    if expected.empty or actual.empty:
        raise ValueError("Requested dates are missing from the data sources")
    missing = expected.difference(actual)
    extra = actual.difference(expected)
    if len(missing) or len(extra):
        raise ValueError(f"Trading-date disagreement: missing prices {missing[:8].tolist()}, missing RF {extra[:8].tolist()}")
    if actual[0] > start + pd.Timedelta(days=7) or actual[-1] < end - pd.Timedelta(days=7):
        raise ValueError("Incomplete beginning or end of requested history")

    returns = prices.pct_change(fill_method=None)
    returns = returns.loc[(returns.index >= start) & (returns.index < end)]
    dataset = returns.join(rf, how="left")
    if not np.isfinite(dataset.to_numpy()).all():
        raise ValueError("Nonfinite returns or missing RF; do not silently drop sessions")
    unusual = (returns.abs() > 0.25).any(axis=1)
    if unusual.any():
        raise ValueError(f"Adjusted daily moves exceed25%; inspect corporate actions: {returns.loc[unusual]}")

    frame.to_csv(raw / "yahoo_adjusted_ohlcv.csv")
    prices.to_csv(raw / "adjusted_close.csv")
    (raw / "french_daily_factors.zip").write_bytes(payload)
    rf.to_csv(raw / "daily_rf.csv")
    dataset.to_csv(processed / "returns_and_rf.csv", float_format="%.17g")
    files = [p for p in raw.iterdir() if p.is_file()] + [processed / "returns_and_rf.csv"]
    manifest = {
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "tickers": config["tickers"], "start": config["start"], "end_exclusive": config["end_exclusive"],
        "first_return": str(dataset.index[0].date()), "last_return": str(dataset.index[-1].date()),
        "rows": len(dataset), "auto_adjust": True, "return_type": "daily arithmetic total-return proxy",
        "sources": {"prices": "Yahoo Finance via yfinance.download", "risk_free": FRENCH_URL},
        "risk_free_units": "daily decimal return; original percentage divided by100",
        "packages": {name: importlib.metadata.version(name) for name in ("numpy", "pandas", "matplotlib", "yfinance")},
        "files": {str(p.relative_to(root)).replace("\\", "/"): sha256(p) for p in files},
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Frozen {len(dataset):,} daily observations, {manifest['first_return']} to {manifest['last_return']}", flush=True)
    return manifest
