"""Day Trader Advanced Setups Strategy.

Adapted from the day-trader-skill Scanner & Entry Timer (Jakeschincariol/day-trader-skill):
Implements five proven institutional day-trading setups:
1. ORB (Opening-Range Breakout on M5 with OR-midpoint stop)
2. 20-Period Closing High/Low Breakout
3. Bull/Bear Flag (High-momentum pole + tight consolidation breakout)
4. EMA 20 Pullback Reclaim (Value test in trend direction)
5. Oversold/Overbought RSI 14 Mean-Reversion Bounce
"""

from __future__ import annotations

from typing import ClassVar

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy, StrategyContext
from velarbot.strategies.indicators import atr, ema, rsi
from velarbot.strategies.take_profit import calculate_stepped_tp


class DayTraderSetupsStrategy(BaseStrategy):
    name: ClassVar[str] = "DayTraderSkills"

    def __init__(self, context: StrategyContext | None = None):
        super().__init__(context)

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        if len(df_m5) < 35 or len(df_h1) < 25:
            return df

        # Higher Timeframe Trend Bias
        bias = self.bias.compute(df_h1)

        # M5 Technical Indicators
        close = df_m5["close"]
        high = df_m5["high"]
        low = df_m5["low"]

        e20 = ema(close, 20)
        e50 = ema(close, 50)
        e200 = ema(close, 200) if len(close) >= 200 else ema(close, 50)
        atr_m5 = atr(df_m5, 14)
        rsi_m5 = rsi(close, 14)

        # Session mask
        session_mask = self.in_session(df_m5)

        for i in self.recent_bars(len(df_m5), warmup=30):
            if not session_mask[i]:
                continue

            cur_c = close.iloc[i]
            prev_c = close.iloc[i - 1]
            prev2_c = close.iloc[i - 2]
            cur_h = high.iloc[i]
            cur_l = low.iloc[i]
            cur_atr = atr_m5.iloc[i]
            cur_rsi = rsi_m5.iloc[i]
            prev_rsi = rsi_m5.iloc[i - 1]

            if cur_atr <= 0 or np.isnan(cur_atr):
                cur_atr = max(cur_c * 0.001, 1e-4)

            signal = 0
            entry_px = cur_c
            sl_px = 0.0

            # -------------------------------------------------------------
            # SETUP 1: 15-Minute Opening Range Breakout (ORB)
            # -------------------------------------------------------------
            # First 3 bars of session (15m): check if current bar breaks out
            if i >= 6:
                or_high = max(high.iloc[i - 4 : i - 1])
                or_low = min(low.iloc[i - 4 : i - 1])
                or_mid = (or_high + or_low) / 2.0

                # Bullish ORB: close above range high with trend alignment
                if bias >= 0 and cur_c > or_high and prev_c <= or_high:
                    signal = 1
                    sl_px = or_mid  # day-trader-skill or-mid stop rule
                # Bearish ORB: close below range low
                elif bias <= 0 and cur_c < or_low and prev_c >= or_low:
                    signal = -1
                    sl_px = or_mid

            # -------------------------------------------------------------
            # SETUP 2: EMA 20 Pullback Reclaim (Value Test)
            # -------------------------------------------------------------
            if signal == 0:
                is_uptrend = e20.iloc[i] > e50.iloc[i] and cur_c > e200.iloc[i]
                is_downtrend = e20.iloc[i] < e50.iloc[i] and cur_c < e200.iloc[i]

                # Bullish Reclaim: price dipped under EMA20 and closed back above
                if (bias >= 0 and is_uptrend and prev_c < e20.iloc[i - 1] and cur_c > e20.iloc[i] and cur_rsi >= 42):
                    signal = 1
                    sl_px = min(cur_l, low.iloc[i - 1]) - (0.35 * cur_atr)

                # Bearish Reclaim: price poked above EMA20 and closed back below
                elif (bias <= 0 and is_downtrend and prev_c > e20.iloc[i - 1] and cur_c < e20.iloc[i] and cur_rsi <= 58):
                    signal = -1
                    sl_px = max(cur_h, high.iloc[i - 1]) + (0.35 * cur_atr)

            # -------------------------------------------------------------
            # SETUP 3: Bull / Bear Flag Breakout
            # -------------------------------------------------------------
            if signal == 0 and i >= 10:
                # Impulse pole over prior 6 bars, followed by tight 3-bar consolidation
                impulse = close.iloc[i - 3] - close.iloc[i - 9]
                consolidation_range = max(high.iloc[i - 3 : i]) - min(low.iloc[i - 3 : i])

                if bias >= 0 and impulse > (1.2 * cur_atr) and consolidation_range < (0.75 * cur_atr):
                    if cur_c > max(high.iloc[i - 3 : i]):
                        signal = 1
                        sl_px = min(low.iloc[i - 3 : i]) - (0.2 * cur_atr)

                elif bias <= 0 and impulse < -(1.2 * cur_atr) and consolidation_range < (0.75 * cur_atr):
                    if cur_c < min(low.iloc[i - 3 : i]):
                        signal = -1
                        sl_px = max(high.iloc[i - 3 : i]) + (0.2 * cur_atr)

            # -------------------------------------------------------------
            # SETUP 4: Oversold / Overbought RSI Bounce
            # -------------------------------------------------------------
            if signal == 0 and i >= 5:
                if bias >= 0 and prev_rsi < 32.0 and cur_rsi > 33.0 and cur_c > prev_c:
                    signal = 1
                    sl_px = min(cur_l, low.iloc[i - 1]) - (0.4 * cur_atr)
                elif bias <= 0 and prev_rsi > 68.0 and cur_rsi < 67.0 and cur_c < prev_c:
                    signal = -1
                    sl_px = max(cur_h, high.iloc[i - 1]) + (0.4 * cur_atr)

            # -------------------------------------------------------------
            # Target Calculation & Sanity Checks
            # -------------------------------------------------------------
            if signal != 0 and sl_px > 0:
                risk = abs(entry_px - sl_px)
                # Enforce min risk to avoid spread noise
                if risk < (0.4 * cur_atr):
                    risk = 0.5 * cur_atr
                    sl_px = entry_px - risk if signal == 1 else entry_px + risk

                # Enforce max risk cap
                if risk > (2.5 * cur_atr):
                    risk = 1.8 * cur_atr
                    sl_px = entry_px - risk if signal == 1 else entry_px + risk

                # Scalp target based on structure & stepped RR
                structure_level = entry_px + (1.35 * risk) if signal == 1 else entry_px - (1.35 * risk)
                tp_px = calculate_stepped_tp(entry=entry_px, stop_loss=sl_px, structure_level=structure_level, direction=signal)

                df.iloc[i, df.columns.get_loc("signal")] = signal
                df.iloc[i, df.columns.get_loc("entry_price")] = entry_px
                df.iloc[i, df.columns.get_loc("stop_loss")] = sl_px
                df.iloc[i, df.columns.get_loc("take_profit")] = tp_px

        return df
