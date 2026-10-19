"""Breakout – Oct 18 spec: tight 20-bar range, decisive close, min RR 1.5."""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.indicators import atr


class Breakout(BaseStrategy):
    name = "Breakout"

    def generate_signals_mtf(self, df_h1: pd.DataFrame, df_m15: pd.DataFrame, df_m5: pd.DataFrame) -> pd.DataFrame:
        # Use M15 as range TF per spec (M15–H1)
        df = self.blank_frame(df_m5)
        src = df_m15 if len(df_m15) >= 30 else df_m5
        if len(src) < 30 or len(df_m5) < 20:
            return df

        a = atr(src, 14)
        i = len(src) - 1
        if i < 25 or pd.isna(a.iloc[i]):
            return df

        window = src.iloc[i - 20 : i]  # prior 20 completed bars only
        rh, rl = float(window["high"].max()), float(window["low"].min())
        span = rh - rl
        if span <= 0 or span > 2.5 * float(a.iloc[i]):
            return df

        # touches
        tol = 0.2 * float(a.iloc[i])
        touch_hi = int((window["high"] >= rh - tol).sum())
        touch_lo = int((window["low"] <= rl + tol).sum())
        if touch_hi < 2 or touch_lo < 2:
            return df

        close = float(src["close"].iloc[i])
        direction = 0
        if close > rh + 0.1 * float(a.iloc[i]):
            direction = 1
        elif close < rl - 0.1 * float(a.iloc[i]):
            direction = -1
        if direction == 0:
            return df

        # HTF filter: H1 EMA50 slope
        if len(df_h1) >= 55:
            from velarbot.strategies.indicators import ema
            e50 = ema(df_h1["close"], 50)
            if direction == 1 and not (e50.iloc[-1] > e50.iloc[-5]):
                return df
            if direction == -1 and not (e50.iloc[-1] < e50.iloc[-5]):
                return df

        if not self.in_session(df).iloc[-1]:
            return df

        j = len(df) - 1
        entry = float(df["close"].iloc[j])
        # Stop: broken boundary - 0.5 ATR
        if direction == 1:
            sl = rh - 0.5 * float(a.iloc[i])
            risk = entry - sl
            if risk <= 0:
                return df
            tp = entry + max(1.5 * risk, 1.0 * span)
        else:
            sl = rl + 0.5 * float(a.iloc[i])
            risk = sl - entry
            if risk <= 0:
                return df
            tp = entry - max(1.5 * risk, 1.0 * span)

        if abs(tp - entry) / risk < 1.5:
            return df
        self.write_signal(df, j, direction, entry, sl, tp)
        return df
