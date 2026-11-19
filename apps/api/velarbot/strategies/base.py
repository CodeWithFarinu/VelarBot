"""Abstract base class + shared plumbing for strategies."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, Tuple

import numpy as np
import pandas as pd

from velarbot.strategies.bias import H1BiasCalculator


@dataclass(frozen=True)
class StrategyContext:
    """Everything a strategy needs from configuration - injected once, never imported."""

    min_h1_ema_sep_atr: float
    allowed_hours_utc: Tuple[int, ...]
    broker_utc_offset_hours: float = 2.0


class BaseStrategy(ABC):
    """Every strategy exposes a unique ``name`` and implements :meth:`generate_signals_mtf`.

    Strategies are stateless, so one instance is created at start-up and reused for every
    symbol and every scan.
    """

    name: ClassVar[str]

    def __init__(self, context: StrategyContext | None = None):
        if context is None:
            context = StrategyContext(min_h1_ema_sep_atr=0.25, allowed_hours_utc=tuple(range(7, 17)), broker_utc_offset_hours=2.0)
        self.context = context
        self.bias = H1BiasCalculator(context.min_h1_ema_sep_atr)

    @abstractmethod
    def generate_signals_mtf(self, df_h1: pd.DataFrame, df_m15: pd.DataFrame, df_m5: pd.DataFrame) -> pd.DataFrame:
        """Return a copy of ``df_m5`` with the columns ``signal`` (1 / -1 / 0), ``entry_price``,
        ``stop_loss`` and ``take_profit`` added. Only the last two bars are evaluated."""

    # ---- helpers -----------------------------------------------------------
    @staticmethod
    def blank_frame(df_m5: pd.DataFrame) -> pd.DataFrame:
        df = df_m5.copy()
        df["signal"] = 0
        df["stop_loss"] = np.nan
        df["take_profit"] = np.nan
        df["entry_price"] = np.nan
        return df

    @staticmethod
    def recent_bars(length: int, warmup: int) -> range:
        """Indices of the (at most) last two bars, never earlier than ``warmup``."""
        return range(max(warmup, length - 2), length)

    def in_session(self, df: pd.DataFrame) -> np.ndarray:
        utc_hours = (df.index.hour - int(self.context.broker_utc_offset_hours)) % 24
        return np.isin(utc_hours, self.context.allowed_hours_utc)

    @staticmethod
    def write_signal(df: pd.DataFrame, i: int, direction: int, entry: float, sl: float, tp: float) -> None:
        df.iloc[i, df.columns.get_loc("signal")] = direction
        df.iloc[i, df.columns.get_loc("entry_price")] = entry
        df.iloc[i, df.columns.get_loc("stop_loss")] = sl
        df.iloc[i, df.columns.get_loc("take_profit")] = tp

    def __repr__(self) -> str:
        return f"<Strategy: {self.name}>"
