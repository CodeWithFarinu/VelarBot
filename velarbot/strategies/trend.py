"""Trend Following - multi-timeframe + H1 bias + stepped TP."""

from __future__ import annotations

import pandas as pd

from velarbot.strategies.base import BaseStrategy, StrategyContext
from velarbot.strategies.indicators import atr, ema
from velarbot.strategies.take_profit import calculate_stepped_tp


class TrendFollowing(BaseStrategy):
    name = "TrendFollowing"

    def __init__(self, context: StrategyContext):
        super().__init__(context)
        self.fast = 20
        self.slow = 50
        self.sl_atr_mult = 1.4
        self.structure_bars = 40

    def generate_signals_mtf(self, df_h1, df_m15, df_m5) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        bias = self.bias.compute(df_h1)
        if bias == 0:
            return df

        atr5 = atr(df)
        ema_fast = ema(df["close"], self.fast)
        in_session = self.in_session(df)
        highs, lows = df_m15["high"], df_m15["low"]

        for i in self.recent_bars(len(df), 30):
            if not in_session[i] or pd.isna(atr5.iloc[i]) or atr5.iloc[i] == 0:
                continue
            close, level = df["close"].iloc[i], ema_fast.iloc[i]

            if bias == 1 and df["low"].iloc[i] <= level and close > level:
                sl = close - self.sl_atr_mult * atr5.iloc[i]
                if close <= sl:
                    continue
                tp = calculate_stepped_tp(close, sl, highs.iloc[-self.structure_bars:].max(), 1)
                self.write_signal(df, i, 1, close, sl, tp)

            elif bias == -1 and df["high"].iloc[i] >= level and close < level:
                sl = close + self.sl_atr_mult * atr5.iloc[i]
                if sl <= close:
                    continue
                tp = calculate_stepped_tp(close, sl, lows.iloc[-self.structure_bars:].min(), -1)
                self.write_signal(df, i, -1, close, sl, tp)
        return df
