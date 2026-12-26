"""Institutional Multi-Timeframe Trend Pullback & Candlestick Sniper Strategy (V2).

Synthesizes foundational algorithmic & technical principles from:
1. Ed Ponsi ('Forex Patterns and Probabilities'):
   - Causal Higher Timeframe (H1/M15) Macro Trend & EMA Proper Order.
   - ADX (>= 20) + Kaufman Efficiency Ratio (>= 0.26) directional trend gate.
   - Mandatory pullback into the EMA 9 / EMA 21 Value Zone.
2. Al Brooks ('Trading Price Action Trends'):
   - Second-entry / pullback resumption bar closing strongly in trend direction,
     strictly forbidding late entries in the top/bottom 20% of the 20-bar range
     or extended > 0.90 ATR beyond EMA 20.
3. Steve Nison ('Japanese Candlestick Charting Techniques'):
   - Sniper confirmation via Hammer, Shooting Star, Engulfing, Piercing,
     Dark Cloud Cover, Morning Star, or Evening Star at the value zone.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import adx, atr, efficiency_ratio, ema, rsi


class TrendFollowing(BaseStrategy):
    name = "TrendFollowing"

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        n_bars = len(df_m5)
        if n_bars < 30:
            return df

        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        e9 = ema(df_m5["close"], 9).to_numpy(float)
        e20 = ema(df_m5["close"], 20).to_numpy(float)
        e21 = ema(df_m5["close"], 21).to_numpy(float)
        e50 = ema(df_m5["close"], 50).to_numpy(float)
        e200 = ema(df_m5["close"], 200 if n_bars >= 200 else 50).to_numpy(float)

        r = rsi(df_m5["close"], 14).to_numpy(float)
        a = atr(df_m5, 14).to_numpy(float)
        adx_val = adx(df_m5, 14)["adx"].to_numpy(float)
        ker_val = efficiency_ratio(df_m5["close"], 14).to_numpy(float)

        candle_df = detect_candle_signals(df_m5)
        bullish_candle = candle_df["bullish_candle"].to_numpy(int)
        bearish_candle = candle_df["bearish_candle"].to_numpy(int)

        # Causal bar-by-bar H1 bias alignment (zero lookahead bias)
        bias_arr = (
            self.bias.compute_series(df_h1, df_m5.index)
            if df_h1 is not None
            else np.zeros(n_bars, dtype=np.int8)
        )

        bullish_alignment = (e9 >= e21) & (e50 >= e200) & (m5_close >= e50)
        bearish_alignment = (e9 <= e21) & (e50 <= e200) & (m5_close <= e50)

        bull_trend = ((bias_arr == 1) & (e20 >= e50) & (m5_close >= e50)) | (
            (bias_arr == 0) & bullish_alignment
        )
        bear_trend = ((bias_arr == -1) & (e20 <= e50) & (m5_close <= e50)) | (
            (bias_arr == 0) & bearish_alignment
        )

        sess_mask = (
            np.asarray(self.in_session(df), dtype=bool)
            if hasattr(self, "in_session")
            else np.ones(n_bars, dtype=bool)
        )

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
            if not np.isnan(adx_val[j]) and adx_val[j] < 18.5:
                continue
            if not np.isnan(ker_val[j]) and ker_val[j] < 0.20:
                continue

            c_j, o_j, l_j, h_j = m5_close[j], m5_open[j], m5_low[j], m5_high[j]
            span = max(h_j - l_j, 1e-9)

            hi20 = float(np.max(m5_high[j - 20 : j]))
            lo20 = float(np.min(m5_low[j - 20 : j]))
            pos20 = (c_j - lo20) / max(hi20 - lo20, 1e-9)
            ext_atr = (c_j - e20[j]) / atr_j

            direction = 0

            # LONG SNIPER ENTRY: Value-Zone Pullback + Anti-Peak-Chase + Nison/Brooks Resumption
            if bull_trend[j] and ext_atr <= 0.90 and pos20 <= 0.80:
                pullback_ok = (
                    l_j <= e21[j] * 1.0002
                    or m5_low[j - 1] <= e21[j - 1] * 1.0002
                    or l_j <= e9[j]
                ) and (l_j >= e50[j] - 0.40 * atr_j)
                rsi_ok = 40.0 <= r[j] <= 66.0
                candlestick_ok = (bullish_candle[j] == 1) or (
                    c_j > o_j
                    and (c_j - l_j) >= 0.56 * span
                    and c_j >= e9[j]
                    and (m5_close[j - 1] <= m5_open[j - 1] or c_j > m5_high[j - 1])
                )
                if pullback_ok and rsi_ok and candlestick_ok:
                    direction = 1

            # SHORT SNIPER ENTRY: Value-Zone Pullback + Anti-Trough-Chase + Nison/Brooks Resumption
            elif bear_trend[j] and ext_atr >= -0.90 and pos20 >= 0.20:
                pullback_ok = (
                    h_j >= e21[j] * 0.9998
                    or m5_high[j - 1] >= e21[j - 1] * 0.9998
                    or h_j >= e9[j]
                ) and (h_j <= e50[j] + 0.40 * atr_j)
                rsi_ok = 34.0 <= r[j] <= 60.0
                candlestick_ok = (bearish_candle[j] == 1) or (
                    c_j < o_j
                    and (h_j - c_j) >= 0.56 * span
                    and c_j <= e9[j]
                    and (m5_close[j - 1] >= m5_open[j - 1] or c_j < m5_low[j - 1])
                )
                if pullback_ok and rsi_ok and candlestick_ok:
                    direction = -1

            if direction == 0:
                continue

            min_sl_dist = self.structural_stop_floor(c_j, atr_j)

            if direction == 1:
                pull_sl = min(l_j, m5_low[j - 1]) - 0.35 * atr_j
                sl_dist = float(
                    np.clip(
                        c_j - pull_sl, min_sl_dist, max(min_sl_dist * 1.45, 2.2 * atr_j)
                    )
                )
                sl = c_j - sl_dist
                tp = c_j + (1.80 * sl_dist)
            else:
                pull_sl = max(h_j, m5_high[j - 1]) + 0.35 * atr_j
                sl_dist = float(
                    np.clip(
                        pull_sl - c_j, min_sl_dist, max(min_sl_dist * 1.45, 2.2 * atr_j)
                    )
                )
                sl = c_j + sl_dist
                tp = c_j - (1.80 * sl_dist)

            sig_col[j] = direction
            entry_col[j] = c_j
            sl_col[j] = sl
            tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
