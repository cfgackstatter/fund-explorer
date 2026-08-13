"""Yahoo Finance metadata and adjusted price history."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import pandas as pd
import yfinance as yf

from fund_explorer.config import START_DATE, YAHOO_META


def format_aum(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    n = float(value)
    if n >= 1e12:
        return f"${n / 1e12:.2f}T"
    if n >= 1e9:
        return f"${n / 1e9:.1f}B"
    if n >= 1e6:
        return f"${n / 1e6:.0f}M"
    return f"${n:,.0f}"


def format_pct(value, as_ratio: bool = False) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    n = float(value)
    if as_ratio:
        n *= 100
    return f"{n:.2f}%"


def _one_meta(ticker: str) -> dict:
    row = {"ticker": ticker}
    try:
        info = yf.Ticker(ticker).info or {}
    except Exception:
        return row
    for key in YAHOO_META:
        row[key] = info.get(key)
    # Prefer totalAssets, fall back to netAssets
    aum = row.get("totalAssets") or row.get("netAssets")
    row["aum"] = aum
    return row


def fetch_metadata(tickers: list[str], max_workers: int = 8) -> pd.DataFrame:
    """Fetch Yahoo fund metadata in parallel (kept modest so it stays snappy)."""
    tickers = sorted({t.upper() for t in tickers if t})
    if not tickers:
        return pd.DataFrame(columns=["ticker", "aum"])

    rows: list[dict] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_one_meta, t): t for t in tickers}
        for fut in as_completed(futures):
            rows.append(fut.result())
    return pd.DataFrame(rows)


def download_prices(tickers: list[str], auto_adjust: bool = True) -> pd.DataFrame:
    """Download adjusted (default) close prices for tickers."""
    tickers = sorted({t.upper() for t in tickers if t})
    if not tickers:
        return pd.DataFrame()

    data = yf.download(
        tickers,
        start=START_DATE,
        end=pd.Timestamp.now(),
        auto_adjust=auto_adjust,
        progress=False,
        threads=True,
    )
    if not isinstance(data, pd.DataFrame) or data.empty:
        return pd.DataFrame()

    closes = data["Close"] if "Close" in data.columns else data
    if isinstance(closes, pd.Series):
        closes = closes.to_frame(name=tickers[0])
    closes.columns = [str(c).upper() for c in closes.columns]
    return closes.ffill()


def inception_str(ts) -> str:
    if ts is None or (isinstance(ts, float) and pd.isna(ts)):
        return ""
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d")
    except Exception:
        return ""
