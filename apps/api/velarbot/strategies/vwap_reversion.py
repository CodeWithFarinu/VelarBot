"""Institutional Statistical Z-Score & VWAP Mean Reversion Strategy (Dr. Ernest Chan V2).

Combines Intraday Anchored Session VWAP +/- 2.0 Sigma Bands with Rolling Bollinger Z-Score
extremes in verified rotational / non-trending market regimes (ADX <= 23 & Kaufman Efficiency Ratio <= 0.40).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import (
    adx,
    atr,
    bollinger_bands,
    efficiency_ratio,
    rsi,
    vwap_bands,
)


class VWAPReversion(BaseStrategy):
    name = "VWAPReversion"

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        n_bars = len(df_m5)
        if n_bars < 35:
            return df

        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        a = atr(df_m5, 14).to_numpy(float)
        r = rsi(df_m5["close"], 14).to_numpy(float)
        adx_val = adx(df_m5, 14)["adx"].to_numpy(float)
        ker_val = efficiency_ratio(df_m5["close"], 14).to_numpy(float)

        v_up, vwap_mid, v_lo = vwap_bands(df_m5, num_std=2.0)
        up_arr = v_up.to_numpy(float)
        vwap_arr = vwap_mid.to_numpy(float)
        low_arr = v_lo.to_numpy(float)

        bb_up_s, bb_mid_s, bb_lo_s = bollinger_bands(df_m5["close"], 20, 2.0)
        bb_up = bb_up_s.to_numpy(float)
        bb_mid = bb_mid_s.to_numpy(float)
        bb_lo = bb_lo_s.to_numpy(float)

        candle_df = detect_candle_signals(df_m5)
        bullish_candle = candle_df["bullish_candle"].to_numpy(int)
        bearish_candle = candle_df["bearish_candle"].to_numpy(int)

        bias_arr = (
            self.bias.compute_series(df_h1, df_m5.index)
            if df_h1 is not None
            else np.zeros(n_bars, dtype=np.int8)
        )
        sess_mask = (
            np.asarray(self.in_session(df_m5), dtype=bool)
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
            if not np.isnan(adx_val[j]) and adx_val[j] > 23.0:
                continue
            if not np.isnan(ker_val[j]) and ker_val[j] > 0.42:
                continue

            c_j, o_j, h_j, l_j = m5_close[j], m5_open[j], m5_high[j], m5_low[j]
            b_j = int(bias_arr[j])
            direction = 0
            target_mean = np.nan

            # 1. VWAP 2-Sigma or Bollinger 2-Sigma Extreme Reclaim (Long)
            vwap_pierce_l = (
                l_j <= low_arr[j] or m5_low[j - 1] <= low_arr[j - 1]
            ) and c_j > low_arr[j]
            bb_pierce_l = (
                (m5_low[j - 1] <= bb_lo[j - 1] or l_j <= bb_lo[j])
                and c_j > bb_lo[j]
                and c_j > o_j
            )
            if (
                b_j >= 0
                and (vwap_pierce_l or bb_pierce_l)
                and (r[j] <= 39.0 or bullish_candle[j] == 1)
            ):
                cand_mean = (
                    vwap_arr[j]
                    if vwap_pierce_l and (vwap_arr[j] - c_j) >= 1.3 * atr_j
                    else bb_mid[j]
                )
                if not np.isnan(cand_mean) and (cand_mean - c_j) >= 1.25 * atr_j:
                    direction = 1
                    target_mean = cand_mean

            # 2. VWAP 2-Sigma or Bollinger 2-Sigma Extreme Reclaim (Short)
            vwap_pierce_s = (
                h_j >= up_arr[j] or m5_high[j - 1] >= up_arr[j - 1]
            ) and c_j < up_arr[j]
            bb_pierce_s = (
                (m5_high[j - 1] >= bb_up[j - 1] or h_j >= bb_up[j])
                and c_j < bb_up[j]
                and c_j < o_j
            )
            if (
                direction == 0
                and b_j <= 0
                and (vwap_pierce_s or bb_pierce_s)
                and (r[j] >= 61.0 or bearish_candle[j] == 1)
            ):
                cand_mean = (
                    vwap_arr[j]
                    if vwap_pierce_s and (c_j - vwap_arr[j]) >= 1.3 * atr_j
                    else bb_mid[j]
                )
                if not np.isnan(cand_mean) and (c_j - cand_mean) >= 1.25 * atr_j:
                    direction = -1
                    target_mean = cand_mean

            if direction == 1:
                sl_dist = self.structural_stop_floor(c_j, atr_j)
                sl = c_j - sl_dist
                tp = max(target_mean, c_j + 1.65 * sl_dist)
                sig_col[j] = 1
                entry_col[j] = c_j
                sl_col[j] = sl
                tp_col[j] = tp
            elif direction == -1:
                sl_dist = self.structural_stop_floor(c_j, atr_j)
                sl = c_j + sl_dist
                tp = min(target_mean, c_j - 1.65 * sl_dist)
                sig_col[j] = -1
                entry_col[j] = c_j
                sl_col[j] = sl
                tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
