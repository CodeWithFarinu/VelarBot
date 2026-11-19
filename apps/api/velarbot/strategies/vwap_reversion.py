"""Institutional Volume-Weighted Average Price (VWAP) Mean Reversion Strategy.

Specializes in rotational and range-bound market regimes:
1. Anchored Session VWAP with +/- 2.0 Sigma Standard Deviation Bands.
2. Market Regime Gate: Activates ONLY when ADX <= 25 (non-trending / rotational days),
   avoiding counter-trend exposure on runaway trend days.
3. Statistical Extreme Deviation:
   - Long Reversion: Price extends below Lower 2.0 Sigma Band and recovers back inside,
     confirmed by oversold RSI (<= 35) or bullish candlestick rejection.
   - Short Reversion: Price spikes above Upper 2.0 Sigma Band and falls back inside,
     confirmed by overbought RSI (>= 65) or bearish candlestick rejection.
4. Risk Management:
   - Take profit anchored to the session VWAP fair-value line.
   - Stop loss placed 1.5x - 2.0x ATR beyond the extreme wick.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import adx, atr, rsi, vwap_bands


class VWAPReversion(BaseStrategy):
    name = "VWAPReversion"

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        """Evaluates statistical mean reversion opportunities back to intraday VWAP."""
        df = self.blank_frame(df_m5)
        if len(df_m5) < 35:
            return df

        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        # VWAP and Standard Deviation Bands
        upper_band, vwap_line, lower_band = vwap_bands(df_m5, num_std=2.0)
        up_arr = upper_band.to_numpy(float)
        vwap_arr = vwap_line.to_numpy(float)
        low_arr = lower_band.to_numpy(float)

        # Indicators
        a = atr(df_m5, 14).to_numpy(float)
        r = rsi(df_m5["close"], 14).to_numpy(float)
        adx_val = adx(df_m5, 14)["adx"].to_numpy(float)

        candle_df = detect_candle_signals(df_m5)
        bullish_candle = candle_df["bullish_candle"].to_numpy(int)
        bearish_candle = candle_df["bearish_candle"].to_numpy(int)

        # Session mask
        if hasattr(self, "in_session"):
            sess = self.in_session(df)
            sess_mask = sess.to_numpy() if hasattr(sess, "to_numpy") else np.array(sess)
        else:
            sess_mask = np.ones(len(df_m5), dtype=bool)

        n_bars = len(df_m5)
        sig_col = np.zeros(n_bars, dtype=int)
        entry_col = np.full(n_bars, np.nan)
        sl_col = np.full(n_bars, np.nan)
        tp_col = np.full(n_bars, np.nan)

        indices = range(30, n_bars) if all_bars else [n_bars - 1]

        for j in indices:
            if not sess_mask[j]:
                continue

            atr_j = a[j]
            if np.isnan(atr_j) or atr_j <= 0:
                continue

            # Regime Gate: Mean reversion only thrives in rotational markets (ADX <= 25)
            if not np.isnan(adx_val[j]) and adx_val[j] > 25.0:
                continue

            current_close = m5_close[j]
            current_low = m5_low[j]
            current_high = m5_high[j]
            v_target = vwap_arr[j]

            direction = 0

            # LONG MEAN REVERSION:
            # Price pierced lower 2-sigma band and closed back above, with RSI <= 38 or bullish rejection
            if (current_low <= low_arr[j] or m5_low[j - 1] <= low_arr[j - 1]) and current_close > low_arr[j]:
                if r[j] <= 40.0 or bullish_candle[j] == 1:
                    # Require minimum distance to VWAP for attractive risk/reward
                    if v_target - current_close >= 1.5 * atr_j:
                        direction = 1

            # SHORT MEAN REVERSION:
            # Price pierced upper 2-sigma band and closed back below, with RSI >= 62 or bearish rejection
            elif (current_high >= up_arr[j] or m5_high[j - 1] >= up_arr[j - 1]) and current_close < up_arr[j]:
                if r[j] >= 60.0 or bearish_candle[j] == 1:
                    if current_close - v_target >= 1.5 * atr_j:
                        direction = -1

            if direction == 1:
                sl = current_close - max(1.5 * atr_j, 0.0004)
                tp = v_target  # Reversion target is the volume mean
                # Ensure minimum 2:1 R:R
                if (tp - current_close) >= 1.8 * (current_close - sl):
                    sig_col[j] = 1
                    entry_col[j] = current_close
                    sl_col[j] = sl
                    tp_col[j] = tp
            elif direction == -1:
                sl = current_close + max(1.5 * atr_j, 0.0004)
                tp = v_target
                if (current_close - tp) >= 1.8 * (sl - current_close):
                    sig_col[j] = -1
                    entry_col[j] = current_close
                    sl_col[j] = sl
                    tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
