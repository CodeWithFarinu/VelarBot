"""Shared technical indicators (previously copy-pasted into every strategy)."""

from __future__ import annotations

import pandas as pd


def true_range(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    return pd.concat(
        [df["high"] - df["low"], (df["high"] - close.shift()).abs(), (df["low"] - close.shift()).abs()],
        axis=1,
    ).max(axis=1)


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Simple-moving-average ATR over the true range."""
    return true_range(df).rolling(period).mean()


def mean_range(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average high-low range (no gaps) - used by the scanner's volatility gate."""
    return (df["high"] - df["low"]).rolling(period).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()
