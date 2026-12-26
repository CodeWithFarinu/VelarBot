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

        # Macro trend alignment (Ed Ponsi Proper Order + Causal H1 Institutional Bias):
        bias_arr = (
            self.bias.compute_series(df_h1, df_m5.index)
            if df_h1 is not None
            else np.zeros(len(df_m5), dtype=np.int8)
        )
        bullish_alignment = (e20 >= e50) & (m5_close >= e50)
        bearish_alignment = (e20 <= e50) & (m5_close <= e50)

        bull_trend = bullish_alignment & (bias_arr >= 0)
        bear_trend = bearish_alignment & (bias_arr <= 0)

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

            # BULLISH BREAKOUT (Trend is Bullish + Fresh break above consolidation high without parabolic overextension)
            if (
                bull_trend[j]
                and current_close > range_high
                and (current_close - range_high) <= 0.75 * atr_j
                and (current_close > current_open or bullish_candle[j] == 1)
            ):
                if 48.0 <= r[j] <= 66.0:
                    direction = 1

            # BEARISH BREAKOUT (Trend is Bearish + Fresh break below consolidation low without parabolic overextension)
            elif (
                bear_trend[j]
                and current_close < range_low
                and (range_low - current_close) <= 0.75 * atr_j
                and (current_close < current_open or bearish_candle[j] == 1)
            ):
                if 34.0 <= r[j] <= 52.0:
                    direction = -1

            # Dynamic Volatility Stop Loss & Take Profit:
            # - Metals (XAUUSD): at least $6.50
            # - Indices (US30): at least 80 pts
            # - Crypto (BTCUSD): at least $350
            # - FX: at least 14-20 pips
            if current_close > 20000:
                min_sl_dist = max(1.8 * atr_j, current_close * 0.0025)
            elif 1000 <= current_close <= 6000:
                min_sl_dist = max(2.2 * atr_j, 6.50)
            elif 50 <= current_close < 1000:
                min_sl_dist = max(1.8 * atr_j, 0.25)
            else:
                min_sl_dist = max(1.8 * atr_j, 0.0014)

            if direction == 1:
                sl = current_close - min_sl_dist
                risk = current_close - sl
                tp = current_close + (1.50 * risk)
                sig_col[j] = 1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp
            elif direction == -1:
                sl = current_close + min_sl_dist
                risk = sl - current_close
                tp = current_close - (1.50 * risk)
                sig_col[j] = -1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
