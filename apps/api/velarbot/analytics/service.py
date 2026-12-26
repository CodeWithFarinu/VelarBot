"""Analytics service: cached history + filtering + metrics. The only thing the web layer talks to."""

from __future__ import annotations

import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from velarbot.analytics.filters import TradeFilter
from velarbot.analytics.metrics import MetricsCalculator
from velarbot.analytics.models import History, Trade
from velarbot.broker.history import MT5HistoryProvider

SORTABLE = {
    "close_time",
    "open_time",
    "symbol",
    "strategy",
    "direction",
    "volume",
    "net",
    "profit",
    "duration_sec",
    "r_multiple",
    "exit_reason",
}


class AnalyticsService:
    def __init__(
        self,
        provider: MT5HistoryProvider,
        calculator: MetricsCalculator,
        cache_ttl_sec: float = 10.0,
        default_days: int = 90,
    ):
        self._provider = provider
        self._calc = calculator
        self._ttl = cache_ttl_sec
        self._default_preset = f"{default_days}d"
        self._cache: Dict[Tuple, Tuple[float, History]] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------ history cache
    def history(
        self, date_from: Optional[datetime], date_to: Optional[datetime]
    ) -> History:
        key = (date_from, date_to)
        with self._lock:
            hit = self._cache.get(key)
            if hit and time.monotonic() - hit[0] < self._ttl:
                return hit[1]
            history = self._provider.fetch(date_from, date_to)
            self._cache = {
                k: v
                for k, v in self._cache.items()
                if time.monotonic() - v[0] < self._ttl
            }
            self._cache[key] = (time.monotonic(), history)
            return history

    def invalidate(self) -> None:
        with self._lock:
            self._cache.clear()

    def now(self) -> datetime:
        return self._provider.broker_now()

    def parse_filter(self, args) -> TradeFilter:
        return TradeFilter.from_args(args, self.now(), self._default_preset)

    # ------------------------------------------------------------ main queries
    def report(self, flt: TradeFilter) -> Dict[str, Any]:
        """Filtered metrics + breakdowns + equity curve + dropdown options."""
        history = self.history(flt.date_from, flt.date_to)
        trades = flt.apply(history.trades)
        data = self._calc.report(trades, history.start_balance)
        data["filters"] = flt.to_dict()
        data["options"] = self._options(history.trades)
        data["account"] = {
            "start_balance": history.start_balance,
            "balance": history.end_balance,
            "net_deposits": history.net_deposits,
            "currency": self._provider.account().get("currency", ""),
        }
        data["broker_time"] = self.now().strftime("%Y-%m-%d %H:%M:%S")
        return data

    def trades_page(
        self,
        flt: TradeFilter,
        sort: str = "close_time",
        order: str = "desc",
        page: int = 1,
        page_size: int = 50,
    ) -> Dict[str, Any]:
        history = self.history(flt.date_from, flt.date_to)
        rows = [t.to_dict() for t in flt.apply(history.trades)]
        sort = sort if sort in SORTABLE else "close_time"
        rows.sort(
            key=lambda r: (r.get(sort) is None, r.get(sort)), reverse=(order != "asc")
        )
        page_size = max(1, min(int(page_size), 500))
        page = max(1, int(page))
        start = (page - 1) * page_size
        return {
            "total": len(rows),
            "page": page,
            "page_size": page_size,
            "pages": max(1, -(-len(rows) // page_size)),
            "items": rows[start : start + page_size],
        }

    @staticmethod
    def _options(trades: List[Trade]) -> Dict[str, List[str]]:
        return {
            "symbol": sorted({t.symbol for t in trades}),
            "strategy": sorted({t.strategy for t in trades}),
            "exit_reason": sorted({t.exit_reason for t in trades}),
        }

    # ------------------------------------------------------------ live pieces for the overview page
    def open_positions(self) -> List[Dict[str, Any]]:
        return self._provider.open_positions()

    def account(self) -> Dict[str, Any]:
        return self._provider.account()

    def recent_overview(self, limit: int = 150) -> Dict[str, Any]:
        """Default-window summary used by ``/api/state`` and the Telegram commands."""
        flt = self.parse_filter({})
        history = self.history(flt.date_from, flt.date_to)
        trades = history.trades
        today = self.now().strftime("%Y-%m-%d")
        today_net = sum(
            t.net for t in trades if t.close_time.strftime("%Y-%m-%d") == today
        )
        wins = sum(1 for t in trades if t.net > 0)
        return {
            "pnl": {
                "trades": len(trades),
                "win_rate": round(wins / len(trades) * 100, 1) if trades else 0,
                "net": round(sum(t.net for t in trades), 2),
                "today": round(today_net, 2),
            },
            "history": [t.to_legacy_row() for t in reversed(trades[-limit:])],
        }

    def realized_pnl_today(self) -> float:
        midnight = self.now().replace(hour=0, minute=0, second=0, microsecond=0)
        return self._provider.realized_pnl_since(midnight)
