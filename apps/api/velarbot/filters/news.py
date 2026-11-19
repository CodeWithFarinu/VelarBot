"""News blackout filter - high impact only, currency-specific, +/- N minutes.

NOTE: the event list below is the original *placeholder* schedule (fixed example days of the
month). Replace ``_events_for_month`` with a real economic-calendar feed before relying on it.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import List, Optional, Set, Tuple

from velarbot.config.clock import utc_now
from velarbot.config.symbols import SymbolCatalog

Event = Tuple[datetime, Set[str]]


class NewsBlackoutFilter:
    def __init__(self, catalog: SymbolCatalog, window_minutes: int = 15):
        self._catalog = catalog
        self._window = window_minutes

    @staticmethod
    def _events_for_month(now: datetime) -> List[Event]:
        year, month = now.year, now.month
        events: List[Event] = []

        def add(day: int, hour: int, minute: int, currencies: List[str]) -> None:
            try:
                events.append((datetime(year, month, day, hour, minute), set(currencies)))
            except ValueError:
                pass

        # First Friday - NFP style (12:30 UTC)
        for day in range(1, 8):
            try:
                if datetime(year, month, day).weekday() == 4:
                    add(day, 12, 30, ["USD", "XAU", "US30"])
                    break
            except ValueError:
                pass

        add(13, 12, 30, ["USD", "XAU", "US30"])   # CPI-style
        add(18, 18, 0, ["USD", "XAU", "US30"])    # FOMC-style
        add(12, 11, 45, ["EUR"])                  # ECB-style
        add(12, 12, 30, ["EUR"])
        add(19, 11, 0, ["GBP"])                   # BOE-style
        add(20, 3, 0, ["JPY"])                    # BOJ-style

        for day in range(1, 29):                  # oil inventories - Wednesdays
            try:
                if datetime(year, month, day).weekday() == 2:
                    add(day, 14, 30, ["USOIL", "USD"])
            except ValueError:
                pass
        return events

    def is_blackout(self, symbol: str, now: Optional[datetime] = None) -> bool:
        now = now or utc_now()
        currencies = self._catalog.currencies_of(symbol)
        if not currencies:
            return False
        limit = timedelta(minutes=self._window).total_seconds()
        return any(
            abs((now - when).total_seconds()) <= limit and currencies & affected
            for when, affected in self._events_for_month(now)
        )
