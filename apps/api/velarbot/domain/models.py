"""Plain data objects shared across layers. No I/O, no MT5."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Optional


class Direction(IntEnum):
    LONG = 1
    SHORT = -1

    @property
    def label(self) -> str:
        return "LONG" if self is Direction.LONG else "SHORT"

    @classmethod
    def from_mt5_type(cls, mt5_type: int) -> "Direction":
        """MT5 position/deal type: 0 = BUY, 1 = SELL."""
        return cls.LONG if mt5_type == 0 else cls.SHORT


@dataclass(frozen=True)
class Signal:
    symbol: str
    strategy: str
    direction: int
    entry_price: float
    stop_loss: float
    take_profit: float
    time: Any
    rr: float
    fund_strength: float = 0.0
    spread: float = 0.0
    spread_r: float = 0.0

    @property
    def direction_label(self) -> str:
        return "LONG" if self.direction == 1 else "SHORT"


@dataclass
class OpenPosition:
    symbol: str
    strategy: str
    direction: int
    volume: float
    entry_price: float
    stop_loss: float
    take_profit: float
    ticket: int = 0


@dataclass(frozen=True)
class CloseEvent:
    """A position that has just closed (SL, TP, manual, dashboard, bot, stop-out)."""

    ticket: int
    symbol: str
    direction: str
    volume: float
    entry: Optional[float]
    exit_price: Optional[float]
    profit: Optional[float]
    reason: str
    strategy: str = ""
    exec_latency_ms: Optional[float] = None
    exec_latency_us: Optional[float] = None
    spread: Optional[float] = None
