"""Shared technical indicators (optimized with NumPy and Pandas)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def true_range(df: pd.DataFrame) -> pd.Series:
    close = df["close"]
    return pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - close.shift()).abs(),
            (df["low"] - close.shift()).abs(),
        ],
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


def sma(series: pd.Series, period: int) -> pd.Series:
    return series.rolling(period).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's Relative Strength Index (RSI)."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)

    # Wilder's smoothing via ewm (alpha = 1/period)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    res = 100.0 - (100.0 / (1.0 + rs))
    return res.fillna(50.0)


def adx(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    """Average Directional Index (ADX) along with +DI and -DI."""
    tr = true_range(df)
    up_move = df["high"] - df["high"].shift(1)
    down_move = df["low"].shift(1) - df["low"]

    plus_dm = pd.Series(
        np.where((up_move > down_move) & (up_move > 0), up_move, 0.0),
        index=df.index,
    )
    minus_dm = pd.Series(
        np.where((down_move > up_move) & (down_move > 0), down_move, 0.0),
        index=df.index,
    )

    smooth_tr = tr.ewm(alpha=1.0 / period, adjust=False).mean()
    smooth_plus = plus_dm.ewm(alpha=1.0 / period, adjust=False).mean()
    smooth_minus = minus_dm.ewm(alpha=1.0 / period, adjust=False).mean()

    plus_di = 100.0 * (smooth_plus / smooth_tr.replace(0.0, np.nan))
    minus_di = 100.0 * (smooth_minus / smooth_tr.replace(0.0, np.nan))

    di_diff = (plus_di - minus_di).abs()
    di_sum = (plus_di + minus_di).replace(0.0, np.nan)
    dx = 100.0 * (di_diff / di_sum)
    adx_series = dx.ewm(alpha=1.0 / period, adjust=False).mean()

    return pd.DataFrame(
        {
            "adx": adx_series.fillna(0.0),
            "plus_di": plus_di.fillna(0.0),
            "minus_di": minus_di.fillna(0.0),
        },
        index=df.index,
    )


def macd(
    series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Moving Average Convergence Divergence."""
    fast_ema = ema(series, fast)
    slow_ema = ema(series, slow)
    macd_line = fast_ema - slow_ema
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def bollinger_bands(
    series: pd.Series, period: int = 20, std_dev: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Bollinger Bands (Upper, Middle SMA, Lower)."""
    mid = sma(series, period)
    std = series.rolling(period).std()
    upper = mid + (std_dev * std)
    lower = mid - (std_dev * std)
    return upper, mid, lower


def stochastic(
    df: pd.DataFrame, k_period: int = 14, d_period: int = 3
) -> tuple[pd.Series, pd.Series]:
    """Fast Stochastic Oscillator (%K, %D)."""
    low_min = df["low"].rolling(k_period).min()
    high_max = df["high"].rolling(k_period).max()
    denom = (high_max - low_min).replace(0.0, np.nan)
    k = 100.0 * ((df["close"] - low_min) / denom)
    d = k.rolling(d_period).mean()
    return k.fillna(50.0), d.fillna(50.0)


def keltner_channels(
    df: pd.DataFrame, period: int = 20, atr_mult: float = 1.5
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Keltner Channels (Upper KC, Mid EMA, Lower KC)."""
    mid = ema(df["close"], period)
    a = atr(df, period)
    upper = mid + (atr_mult * a)
    lower = mid - (atr_mult * a)
    return upper, mid, lower


def vwap_bands(
    df: pd.DataFrame, num_std: float = 2.0
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Intraday Volume-Weighted Average Price with Standard Deviation Bands.

    Anchored to each calendar day's start.
    """
    tp = (df["high"] + df["low"] + df["close"]) / 3.0
    vol = (
        df["tick_volume"]
        if "tick_volume" in df.columns
        else (
            df["volume"] if "volume" in df.columns else pd.Series(1.0, index=df.index)
        )
    )
    # Ensure volume is positive
    vol = vol.replace(0, 1.0).fillna(1.0)

    # Group by calendar date for intraday anchoring
    dates = df.index.strftime("%Y-%m-%d")
    tp_vol = tp * vol

    cum_tp_vol = tp_vol.groupby(dates).cumsum()
    cum_vol = vol.groupby(dates).cumsum()
    vwap_series = cum_tp_vol / cum_vol

    dev_sq = vol * ((tp - vwap_series) ** 2)
    cum_dev_sq = dev_sq.groupby(dates).cumsum()
    vwap_std = np.sqrt(cum_dev_sq / cum_vol).replace(0.0, np.nan).fillna(0.0)

    upper = vwap_series + (num_std * vwap_std)
    lower = vwap_series - (num_std * vwap_std)
    return upper, vwap_series, lower


def efficiency_ratio(series: pd.Series, period: int = 14) -> pd.Series:
    """Kaufman's Efficiency Ratio (KER): 1.0 = Pure Trend, 0.0 = Pure Noise/Range."""
    direction = (series - series.shift(period)).abs()
    volatility = series.diff().abs().rolling(period).sum()
    er = direction / volatility.replace(0.0, np.nan)
    return er.fillna(0.5)
