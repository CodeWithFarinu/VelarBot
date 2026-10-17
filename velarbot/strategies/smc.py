"""SMC (Smart Money Concepts) - multi-timeframe + H1 bias + stepped TP."""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy, StrategyContext
from velarbot.strategies.indicators import atr
from velarbot.strategies.take_profit import calculate_stepped_tp


class SMC(BaseStrategy):
    name = "SMC"

    def __init__(self, context: StrategyContext):
        super().__init__(context)
        self.swing_lookback = 5
        self.momentum_atr = 0.7
        self.sl_buffer_atr = 0.15
        self.structure_bars = 50

    def last_swings(self, df: pd.DataFrame):
        """Most recent swing high / swing low (NaN if none). A swing is a bar whose high/low is
        the extreme of the surrounding ``2n + 1`` bars; the first/last ``n`` bars never qualify."""
        n = self.swing_lookback
        window = 2 * n + 1
        highs, lows = df["high"], df["low"]
        swing_high = highs[highs == highs.rolling(window, center=True).max()].dropna()
        swing_low = lows[lows == lows.rolling(window, center=True).min()].dropna()
        return (swing_high.iloc[-1] if len(swing_high) else np.nan,
                swing_low.iloc[-1] if len(swing_low) else np.nan)

    def generate_signals_mtf(self, df_h1, df_m15, df_m5) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        bias = self.bias.compute(df_h1)
        if bias == 0:
            return df

        last_sh, last_sl = self.last_swings(df_m15)
        atr5 = atr(df)
        in_session = self.in_session(df)
        highs, lows = df_m15["high"], df_m15["low"]

        for i in self.recent_bars(len(df), 30):
            if not in_session[i] or pd.isna(atr5.iloc[i]) or atr5.iloc[i] == 0:
                continue
            close = df["close"].iloc[i]

            direction = 0
            if bias == 1 and not pd.isna(last_sh) and close > last_sh:
                direction = 1
            elif bias == -1 and not pd.isna(last_sl) and close < last_sl:
                direction = -1
            if direction == 0:
                continue
            if abs(close - df["close"].iloc[i - 3]) < self.momentum_atr * atr5.iloc[i]:
                continue

            if direction == 1:
                sl = df["low"].iloc[i - 10:i + 1].min() - self.sl_buffer_atr * atr5.iloc[i]
                if close <= sl:
                    continue
                tp = calculate_stepped_tp(close, sl, highs.iloc[-self.structure_bars:].max(), 1)
            else:
                sl = df["high"].iloc[i - 10:i + 1].max() + self.sl_buffer_atr * atr5.iloc[i]
                if sl <= close:
                    continue
                tp = calculate_stepped_tp(close, sl, lows.iloc[-self.structure_bars:].min(), -1)

            self.write_signal(df, i, direction, close, sl, tp)
        return df
