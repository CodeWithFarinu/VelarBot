"""SMC Silver Bullet – Oct 18 simplified live rules.

Window ~10:00-11:00 New York ≈ 14:00-15:00 UTC (EST) / 15:00-16:00 (EDT).
We accept hours 14,15,16 UTC. Bias from H1 premium/discount. Sweep + displacement + FVG.
Fresh cross only; wide stops skipped.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.indicators import atr


class SMC(BaseStrategy):
    name = "SMC"
    SB_HOURS = {14, 15, 16}  # NY 10:00 window family in UTC

    def _swings(self, df: pd.DataFrame, n: int = 3):
        sh = pd.Series(np.nan, index=df.index)
        sl = pd.Series(np.nan, index=df.index)
        for i in range(n, len(df) - n):
            if df["high"].iloc[i] == df["high"].iloc[i - n : i + n + 1].max():
                sh.iloc[i] = df["high"].iloc[i]
            if df["low"].iloc[i] == df["low"].iloc[i - n : i + n + 1].min():
                sl.iloc[i] = df["low"].iloc[i]
        return sh, sl

    def generate_signals_mtf(self, df_h1: pd.DataFrame, df_m15: pd.DataFrame, df_m5: pd.DataFrame) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        if len(df_m5) < 40 or len(df_h1) < 30:
            return df

        j = len(df) - 1
        hour = df.index[j].hour
        if hour not in self.SB_HOURS:
            return df
        if not self.in_session(df).iloc[j]:
            return df

        # H1 premium/discount bias
        h1_hi = float(df_h1["high"].iloc[-50:].max())
        h1_lo = float(df_h1["low"].iloc[-50:].min())
        mid = (h1_hi + h1_lo) / 2.0
        price_h1 = float(df_h1["close"].iloc[-1])
        bias = 1 if price_h1 < mid else (-1 if price_h1 > mid else 0)
        if bias == 0:
            return df

        a = atr(df, 14)
        if pd.isna(a.iloc[j]) or a.iloc[j] <= 0:
            return df
        atr_j = float(a.iloc[j])

        sh, sl = self._swings(df_m15 if len(df_m15) > 20 else df, 3)
        pools_hi = sh.dropna().tail(5)
        pools_lo = sl.dropna().tail(5)

        close = float(df["close"].iloc[j])
        prev = float(df["close"].iloc[j - 1])
        high = float(df["high"].iloc[j])
        low = float(df["low"].iloc[j])

        # Sweep opposite to bias then close back
        swept = False
        sweep_extreme = None
        if bias == 1 and len(pools_lo):
            pool = float(pools_lo.iloc[-1])
            if low < pool and close > pool and prev >= pool:
                swept = True
                sweep_extreme = low
        if bias == -1 and len(pools_hi):
            pool = float(pools_hi.iloc[-1])
            if high > pool and close < pool and prev <= pool:
                swept = True
                sweep_extreme = high
        if not swept or sweep_extreme is None:
            return df

        # Displacement body >= 0.8 ATR in bias direction
        body = abs(close - float(df["open"].iloc[j]))
        if body < 0.8 * atr_j:
            return df
        if bias == 1 and close <= float(df["open"].iloc[j]):
            return df
        if bias == -1 and close >= float(df["open"].iloc[j]):
            return df

        # Simple FVG: gap vs bar j-2
        if j < 2:
            return df
        if bias == 1:
            # bullish FVG: low[j] > high[j-2]
            if not (low > float(df["high"].iloc[j - 2])):
                return df
            fvg_mid = (low + float(df["high"].iloc[j - 2])) / 2.0
            entry = fvg_mid
            sl = sweep_extreme - 0.1 * atr_j
            if entry - sl > 2.0 * atr_j or entry <= sl:
                return df
            risk = entry - sl
            tp = entry + 2.0 * risk
        else:
            if not (high < float(df["low"].iloc[j - 2])):
                return df
            fvg_mid = (high + float(df["low"].iloc[j - 2])) / 2.0
            entry = fvg_mid
            sl = sweep_extreme + 0.1 * atr_j
            if sl - entry > 2.0 * atr_j or sl <= entry:
                return df
            risk = sl - entry
            tp = entry - 2.0 * risk

        self.write_signal(df, j, bias, float(entry), float(sl), float(tp))
        return df
