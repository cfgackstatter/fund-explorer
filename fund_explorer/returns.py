"""Windowing and cumulative return helpers."""

from __future__ import annotations

from datetime import datetime

import pandas as pd

from fund_explorer.config import PERIODS


def window_start(period: str, *indexes: pd.DatetimeIndex) -> pd.Timestamp:
    now = pd.Timestamp.now()
    spec = PERIODS[period]
    if spec == "ytd":
        start = pd.Timestamp(f"{datetime.now().year}-01-01")
    elif spec == "max":
        start = min(idx.min() for idx in indexes)
    else:
        start = now - pd.DateOffset(months=spec)
    return max(start, *(idx.min() for idx in indexes))


def cumulative_pct(series: pd.Series) -> pd.Series:
    clean = series.dropna()
    if clean.empty:
        return clean
    return (clean / clean.iloc[0] - 1) * 100


def multi_fund_returns(
    prices: pd.DataFrame,
    tickers: list[str],
    period: str,
) -> pd.DataFrame:
    """Cumulative % returns for each ticker over a shared window."""
    cols = [t for t in tickers if t in prices.columns]
    if not cols:
        return pd.DataFrame()

    frame = prices[cols].dropna(how="all")
    if frame.empty:
        return pd.DataFrame()

    start = window_start(period, frame.index)
    frame = frame.loc[start:].dropna(how="all")
    firsts = [idx for t in cols if (idx := frame[t].first_valid_index()) is not None]
    if not firsts:
        return pd.DataFrame()
    frame = frame.loc[max(firsts) :]
    out = {t: cumulative_pct(frame[t]) for t in cols}
    return pd.DataFrame(out)
