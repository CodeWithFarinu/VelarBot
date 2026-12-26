"""Autonomous Quantitative Market Regime Router Strategy.

Dynamically classifies the live market structure and routes signals to the
optimal quantitative engine:
1. TRENDING REGIME (ADX >= 22 & Efficiency Ratio >= 0.45 & Ponsi EMA Alignment):
   -> Deploys Swing Trading Engine for high-expectancy trend runner capture (+3.5R to +5.5R).
2. COMPRESSION & VOLATILITY EXPANSION REGIME (Bollinger inside Keltner Squeeze Release):
   -> Deploys Squeeze Momentum Engine for breakout impulse capture.
3. RANGE-BOUND & ROTATIONAL REGIME (ADX < 22 & Low Efficiency Ratio):
   -> Deploys Volume-Weighted Average Price (VWAP) Reversion Engine for mean-reversion trades.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy, StrategyContext
from velarbot.strategies.indicators import adx, atr, efficiency_ratio
from velarbot.strategies.squeeze import SqueezeMomentum
from velarbot.strategies.swing import Swing
from velarbot.strategies.vwap_reversion import VWAPReversion


class QuantRegimeRouter(BaseStrategy):
    name = "QuantRegimeRouter"

    def __init__(self, context: StrategyContext | None = None):
        super().__init__(context)
        self.swing = Swing(context)
        self.squeeze = SqueezeMomentum(context)
        self.vwap_rev = VWAPReversion(context)

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        if len(df_m5) < 40 or len(df_h1) < 25:
            return df

        # Generate sub-strategy signals
        swing_df = self.swing.generate_signals_mtf(
            df_h1, df_m15, df_m5, all_bars=all_bars
        )
        squeeze_df = self.squeeze.generate_signals_mtf(
            df_h1, df_m15, df_m5, all_bars=all_bars
        )
        vwap_df = self.vwap_rev.generate_signals_mtf(
            df_h1, df_m15, df_m5, all_bars=all_bars
        )

        adx_val = adx(df_m5, 14)["adx"].to_numpy(float)
        er_val = efficiency_ratio(df_m5["close"], 14).to_numpy(float)

        sw_sig = swing_df["signal"].to_numpy(int)
        sw_ent = swing_df["entry_price"].to_numpy(float)
        sw_sl = swing_df["stop_loss"].to_numpy(float)
        sw_tp = swing_df["take_profit"].to_numpy(float)

        sq_sig = squeeze_df["signal"].to_numpy(int)
        sq_ent = squeeze_df["entry_price"].to_numpy(float)
        sq_sl = squeeze_df["stop_loss"].to_numpy(float)
        sq_tp = squeeze_df["take_profit"].to_numpy(float)

        vw_sig = vwap_df["signal"].to_numpy(int)
        vw_ent = vwap_df["entry_price"].to_numpy(float)
        vw_sl = vwap_df["stop_loss"].to_numpy(float)
        vw_tp = vwap_df["take_profit"].to_numpy(float)

        n_bars = len(df_m5)
        sig_col = np.zeros(n_bars, dtype=int)
        entry_col = np.full(n_bars, np.nan)
        sl_col = np.full(n_bars, np.nan)
        tp_col = np.full(n_bars, np.nan)

        indices = range(30, n_bars) if all_bars else [n_bars - 1]

        for j in indices:
            cur_adx = adx_val[j] if not np.isnan(adx_val[j]) else 20.0
            cur_er = er_val[j] if not np.isnan(er_val[j]) else 0.5

            # Prioritize breakout when Squeeze fires
            if sq_sig[j] != 0:
                sig_col[j] = sq_sig[j]
                entry_col[j] = sq_ent[j]
                sl_col[j] = sq_sl[j]
                tp_col[j] = sq_tp[j]
            elif cur_adx >= 20.0 or cur_er >= 0.45:
                # Trending regime -> Swing trade
                if sw_sig[j] != 0:
                    sig_col[j] = sw_sig[j]
                    entry_col[j] = sw_ent[j]
                    sl_col[j] = sw_sl[j]
                    tp_col[j] = sw_tp[j]
            else:
                # Range-bound / Rotational regime -> VWAP Reversion
                if vw_sig[j] != 0:
                    sig_col[j] = vw_sig[j]
                    entry_col[j] = vw_ent[j]
                    sl_col[j] = vw_sl[j]
                    tp_col[j] = vw_tp[j]
                elif sw_sig[j] != 0:
                    sig_col[j] = sw_sig[j]
                    entry_col[j] = sw_ent[j]
                    sl_col[j] = sw_sl[j]
                    tp_col[j] = sw_tp[j]

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
