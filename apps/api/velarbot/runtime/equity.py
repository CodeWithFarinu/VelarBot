"""Equity curve recording + drawdown guard.

The peak is held in memory per process (same semantics as before: it resets when the bot
restarts). The bot process calls :meth:`record` every cycle; the dashboard calls :meth:`drawdown`.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict


class EquityTracker:
    def __init__(
        self,
        equity_file: Path,
        account_provider: Callable[[], Dict[str, Any]],
        max_drawdown_pct: float,
        enabled: bool = True,
    ):
        self._file = equity_file
        self._account = account_provider
        self._limit = max_drawdown_pct
        self._enabled = enabled
        self._peak = 0.0
        self._lock = threading.Lock()

    def _drawdown_fraction(self, equity: float) -> float:
        if equity > self._peak:
            self._peak = equity
        return (self._peak - equity) / self._peak if self._peak > 0 else 0.0

    def record(self) -> bool:
        """Append a curve point. Returns True when the drawdown limit is breached."""
        if not self._enabled:
            return False
        try:
            acc = self._account()
            equity = acc["equity"]
            if equity <= 0:
                return False
            with self._lock:
                dd = self._drawdown_fraction(equity)
                row = {
                    "t": round(time.time(), 1),
                    "equity": equity,
                    "balance": acc["balance"],
                    "peak": round(self._peak, 2),
                    "drawdown": round(dd, 4),
                }
            with open(self._file, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            return dd >= self._limit
        except Exception:
            return False

    def drawdown(self) -> Dict[str, Any]:
        equity = self._account()["equity"]
        with self._lock:
            dd = self._drawdown_fraction(equity)
            peak = self._peak
        return {
            "equity": equity,
            "peak": round(peak, 2),
            "drawdown_pct": round(dd * 100, 2),
            "limit_pct": round(self._limit * 100, 1),
            "breached": dd >= self._limit,
        }

    @property
    def limit_pct(self) -> float:
        return round(self._limit * 100, 1)
