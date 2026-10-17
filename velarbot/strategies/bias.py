"""Shared H1 bias - requires clear EMA separation."""

from __future__ import annotations

from typing import Optional

import pandas as pd

from velarbot.strategies.indicators import atr, ema


class H1BiasCalculator:
    def __init__(self, min_sep_atr: float, fast: int = 20, slow: int = 50):
        self.min_sep_atr = min_sep_atr
        self.fast = fast
        self.slow = slow

    def compute(self, df_h1: Optional[pd.DataFrame]) -> int:
        """Return 1 (bullish), -1 (bearish) or 0 (no clear bias)."""
        if df_h1 is None or len(df_h1) < self.slow + 5:
            return 0

        close = df_h1["close"]
        fast, slow = ema(close, self.fast), ema(close, self.slow)
        atr_val = atr(df_h1).iloc[-1]
        if pd.isna(atr_val) or atr_val <= 0:
            return 0
        if abs(fast.iloc[-1] - slow.iloc[-1]) < self.min_sep_atr * atr_val:
            return 0
        if fast.iloc[-1] > slow.iloc[-1]:
            return 1
        if fast.iloc[-1] < slow.iloc[-1]:
            return -1
        return 0
