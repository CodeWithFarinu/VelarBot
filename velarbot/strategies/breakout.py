"""Breakout - multi-timeframe + H1 bias + stepped TP."""

from __future__ import annotations

import pandas as pd

from velarbot.strategies.base import BaseStrategy, StrategyContext
from velarbot.strategies.indicators import atr
from velarbot.strategies.take_profit import calculate_stepped_tp


class Breakout(BaseStrategy):
    name = "Breakout"

    def __init__(self, context: StrategyContext):
        super().__init__(context)
        self.lookback = 16
        self.min_range_atr = 1.0
        self.buffer_atr = 0.12
        self.structure_bars = 50

    def generate_signals_mtf(self, df_h1, df_m15, df_m5) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        bias = self.bias.compute(df_h1)
        if bias == 0:
            return df

        atr15_val = atr(df_m15).iloc[-2]
        range_high = df_m15["high"].rolling(self.lookback).max().iloc[-2]
        range_low = df_m15["low"].rolling(self.lookback).min().iloc[-2]
        if pd.isna(range_high) or pd.isna(range_low) or pd.isna(atr15_val) or atr15_val == 0:
            return df
        if (range_high - range_low) < self.min_range_atr * atr15_val:
            return df

        atr5 = atr(df)
        in_session = self.in_session(df)
        highs, lows = df_m15["high"], df_m15["low"]

        for i in self.recent_bars(len(df), 20):
            if not in_session[i] or pd.isna(atr5.iloc[i]) or atr5.iloc[i] == 0:
                continue
            close = df["close"].iloc[i]
            buffer = self.buffer_atr * atr5.iloc[i]

            if bias == 1 and close > range_high + buffer:
                sl = range_low
                if close <= sl:
                    continue
                tp = calculate_stepped_tp(close, sl, highs.iloc[-self.structure_bars:].max(), 1)
                self.write_signal(df, i, 1, close, sl, tp)

            elif bias == -1 and close < range_low - buffer:
                sl = range_high
                if sl <= close:
                    continue
                tp = calculate_stepped_tp(close, sl, lows.iloc[-self.structure_bars:].min(), -1)
                self.write_signal(df, i, -1, close, sl, tp)
        return df
