from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, Optional

import pandas as pd

from .models import PatternMatch


@dataclass(frozen=True)
class PatternContext:
    pivot_order: int = 3
    min_separation: int = 5
    max_span: int = 80
    max_confirmation_bars: int = 35
    peak_tolerance_pct: float = 0.012
    shoulder_tolerance_pct: float = 0.025
    min_depth_atr: float = 1.0
    weight: float = 0.0


class BasePattern(ABC):
    name: ClassVar[str]
    direction: ClassVar[str] = "BEARISH"

    def __init__(self, context: PatternContext):
        self.context = context

    @abstractmethod
    def detect(
        self, df: pd.DataFrame, include_developing: bool = True
    ) -> list[PatternMatch]:
        """Detect patterns using only candles available in ``df``.

        The caller is responsible for passing closed candles when a live/non-repainting
        result is required. A detector must never look beyond the supplied dataframe.
        """

    @staticmethod
    def validate_frame(df: pd.DataFrame) -> pd.DataFrame:
        required = {"open", "high", "low", "close"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"Missing OHLC columns: {sorted(missing)}")
        if len(df) < 20:
            return pd.DataFrame(columns=df.columns)
        out = df.copy()
        out = out.sort_index()
        for col in required:
            out[col] = pd.to_numeric(out[col], errors="coerce")
        return out.dropna(subset=list(required))

    @staticmethod
    def _time(value) -> int:
        ts = pd.Timestamp(value)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        return int(ts.timestamp())
