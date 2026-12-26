"""Shared H1 bias - requires clear EMA separation."""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from velarbot.strategies.indicators import atr, ema


class H1BiasCalculator:
    def __init__(self, min_sep_atr: float, fast: int = 20, slow: int = 50):
        self.min_sep_atr = min_sep_atr
        self.fast = fast
        self.slow = slow

    def compute(self, df_h1: Optional[pd.DataFrame]) -> int:
        """Return 1 (bullish), -1 (bearish) or 0 (no clear bias) on the latest completed H1 bar."""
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

    def compute_series(
        self,
        df_h1: Optional[pd.DataFrame],
        target_index: pd.Index,
        htf_seconds: int = 3600,
    ) -> np.ndarray:
        """Strictly causal bar-by-bar HTF bias aligned to ``target_index`` without lookahead.

        An HTF candle stamped at open time ``t`` only completes at ``t + htf_seconds``.
        """
        n = len(target_index)
        if df_h1 is None or len(df_h1) < self.slow + 5 or n == 0:
            return np.zeros(n, dtype=np.int8)

        close = df_h1["close"]
        fast = ema(close, self.fast).to_numpy(float)
        slow = ema(close, self.slow).to_numpy(float)
        atr_arr = atr(df_h1).to_numpy(float)

        valid_atr = (~np.isnan(atr_arr)) & (atr_arr > 0)
        sep_ok = valid_atr & (
            np.abs(fast - slow) >= self.min_sep_atr * np.maximum(atr_arr, 1e-9)
        )
        raw_bias = np.where(
            sep_ok & (fast > slow), 1, np.where(sep_ok & (fast < slow), -1, 0)
        ).astype(np.int8)

        try:
            htf_close_ns = df_h1.index.asi8 + int(htf_seconds * 1_000_000_000)
            tgt_ns = target_index.asi8
            idx = np.searchsorted(htf_close_ns, tgt_ns, side="right") - 1
            out = np.zeros(n, dtype=np.int8)
            ok = idx >= 0
            out[ok] = raw_bias[idx[ok]]
            return out
        except Exception:
            scalar = self.compute(df_h1)
            return np.full(n, scalar, dtype=np.int8)
