"""Trend following – Oct 18 spec adapted to live MTF feed.

Primary trend logic on H1 (proxy for H4 when H4 not passed). Entry marked on M5 last closed bar.
EMA20 > EMA50 > EMA200, pullback to EMA20 zone, trigger close above prior high.
Stop 2x ATR(20); target 2R minimum (live needs a TP; trail handled by trade manager).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.indicators import atr, ema


class TrendFollowing(BaseStrategy):
    name = "TrendFollowing"

    def generate_signals_mtf(self, df_h1: pd.DataFrame, df_m15: pd.DataFrame, df_m5: pd.DataFrame) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        if len(df_h1) < 220 or len(df_m5) < 30:
            return df

        h = df_h1.copy()
        h["ema20"] = ema(h["close"], 20)
        h["ema50"] = ema(h["close"], 50)
        h["ema200"] = ema(h["close"], 200)
        h_atr = atr(h, 20)
        i = len(h) - 1
        if i < 200 or pd.isna(h["ema200"].iloc[i]) or pd.isna(h_atr.iloc[i]):
            return df

        e20, e50, e200 = h["ema20"].iloc[i], h["ema50"].iloc[i], h["ema200"].iloc[i]
        e200_prev = h["ema200"].iloc[i - 10]
        up = e20 > e50 > e200 and e200 > e200_prev
        down = e20 < e50 < e200 and e200 < e200_prev
        if not up and not down:
            return df

        # Pullback on H1: low into EMA20 zone, close still beyond EMA50
        low_i, close_i = h["low"].iloc[i], h["close"].iloc[i]
        if up and not (low_i <= e20 and close_i > e50):
            return df
        if down and not (low_i >= e20 and close_i < e50):
            return df

        # Trigger: H1 close beyond prior bar high/low
        if up and not (close_i > h["high"].iloc[i - 1]):
            return df
        if down and not (close_i < h["low"].iloc[i - 1]):
            return df

        if not self.in_session(df).iloc[-1]:
            return df

        j = len(df) - 1
        entry = float(df["close"].iloc[j])
        a = float(h_atr.iloc[i])
        if a <= 0:
            return df
        if up:
            sl = entry - 2.0 * a
            tp = entry + 4.0 * a  # 2R vs 2ATR stop
            self.write_signal(df, j, 1, entry, sl, tp)
        else:
            sl = entry + 2.0 * a
            tp = entry - 4.0 * a
            self.write_signal(df, j, -1, entry, sl, tp)
        return df
