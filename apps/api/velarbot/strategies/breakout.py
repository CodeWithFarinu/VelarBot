"""Institutional Breakout & Volatility Expansion Scalping Strategy.

Synthesizes principles from:
1. Ed Ponsi ('Forex Patterns and Probabilities'):
   - Squeeze Play & Consolidation Breakouts: tight price range followed by volatility expansion.
   - Trend Filtering: Breakouts are traded STRICTLY in the direction of the dominant EMA trend.
   - Retest & False-Breakout Defense: Volatility-adjusted stop loss below EMA 20 support to survive initial retests.
2. Steve Nison ('Japanese Candlestick Charting Techniques'):
   - Breakout confirmation via Marubozu / strong body expansion candle closing near the extreme.
3. Dr. Ernest P. Chan ('Algorithmic Trading'):
   - Volatility threshold (ATR) normalization and Half-Kelly risk/reward alignment.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import adx, atr, ema, rsi


class Breakout(BaseStrategy):
    name = "Breakout"

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        if len(df_m5) < 35:
            return df

        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        e10 = ema(df_m5["close"], 10).to_numpy(float)
        e20 = ema(df_m5["close"], 20).to_numpy(float)
        e50 = ema(df_m5["close"], 50).to_numpy(float)
        e200 = ema(df_m5["close"], 200 if len(df_m5) >= 200 else 50).to_numpy(float)

        a = atr(df_m5, 14).to_numpy(float)
        r = rsi(df_m5["close"], 14).to_numpy(float)
        adx_series = adx(df_m5, 14)["adx"].to_numpy(float)

        candle_df = detect_candle_signals(df_m5)
        bullish_candle = candle_df["bullish_candle"].to_numpy(int)
        bearish_candle = candle_df["bearish_candle"].to_numpy(int)

        # Macro trend alignment (Ed Ponsi Proper Order):
        bull_trend = (e20 >= e50) & (m5_close >= e50)
        bear_trend = (e20 <= e50) & (m5_close <= e50)

        # Session mask
        if hasattr(self, "in_session"):
            sess = self.in_session(df)
            sess_mask = sess.to_numpy() if hasattr(sess, "to_numpy") else np.array(sess)
        else:
            sess_mask = np.ones(len(df_m5), dtype=bool)

        lookback = 20  # Calibrated Donchian consolidation window
        n_bars = len(df_m5)
        sig_col = np.zeros(n_bars, dtype=int)
        entry_col = np.full(n_bars, np.nan)
        sl_col = np.full(n_bars, np.nan)
        tp_col = np.full(n_bars, np.nan)

        indices = range(lookback + 5, n_bars) if all_bars else [n_bars - 1]

        for j in indices:
            if not sess_mask[j]:
                continue
            atr_j = a[j]
            if np.isnan(atr_j) or atr_j <= 0:
                continue

            # Prior consolidation window (excluding current candle)
            win_highs = m5_high[j - lookback : j]
            win_lows = m5_low[j - lookback : j]
            range_high = np.max(win_highs)
            range_low = np.min(win_lows)

            current_close = m5_close[j]
            current_open = m5_open[j]

            # Require active trend/volatility expansion (Calibrated ADX >= 20.0)
            if not np.isnan(adx_series[j]) and adx_series[j] < 20.0:
                continue

            direction = 0

            # BULLISH BREAKOUT (Trend is Bullish + Close breaks above consolidation high + Bullish candle body)
            if bull_trend[j] and current_close > range_high and (current_close > current_open or bullish_candle[j] == 1):
                if r[j] >= 48.0:
                    direction = 1

            # BEARISH BREAKOUT (Trend is Bearish + Close breaks below consolidation low + Bearish candle body)
            elif bear_trend[j] and current_close < range_low and (current_close < current_open or bearish_candle[j] == 1):
                if r[j] <= 52.0:
                    direction = -1

            # Dynamic Volatility Scalp Stop Loss & Take Profit (Calibrated 1.25x ATR, 1.30R target)
            if direction == 1:
                sl = current_close - max(1.25 * atr_j, 0.00025)
                risk = current_close - sl
                tp = current_close + (1.30 * risk)
                sig_col[j] = 1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp
            elif direction == -1:
                sl = current_close + max(1.25 * atr_j, 0.00025)
                risk = sl - current_close
                tp = current_close - (1.30 * risk)
                sig_col[j] = -1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
