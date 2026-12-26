"""News blackout filter - live economic calendar feed + fallback schedule, +/- N minutes."""

from __future__ import annotations

import json
import logging
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Set, Tuple

from velarbot.config.clock import utc_now
from velarbot.config.symbols import SymbolCatalog

log = logging.getLogger(__name__)

Event = Tuple[datetime, Set[str]]
CALENDAR_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


class NewsBlackoutFilter:
    def __init__(
        self,
        catalog: SymbolCatalog,
        window_minutes: int = 15,
        cache_ttl_sec: int = 14400,
    ):
        self._catalog = catalog
        self._window = window_minutes
        self._cache_ttl = cache_ttl_sec
        self._live_events: List[Tuple[datetime, Set[str], str]] = []
        self._last_fetch: float = 0.0

    def _fetch_live_calendar(self) -> List[Tuple[datetime, Set[str], str]]:
        """Fetch this week's economic calendar in UTC; fail gracefully if offline."""
        now_mono = time.monotonic()
        if self._live_events and (now_mono - self._last_fetch) < self._cache_ttl:
            return self._live_events

        try:
            req = urllib.request.Request(
                CALENDAR_URL,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; VelarBot-Calendar/2.1)"
                },
            )
            with urllib.request.urlopen(req, timeout=4) as resp:
                raw = json.loads(resp.read().decode("utf-8"))

            parsed: List[Tuple[datetime, Set[str], str]] = []
            for item in raw:
                if str(item.get("impact", "")).lower() != "high":
                    continue
                country = str(item.get("country", "")).upper().strip()
                date_str = str(item.get("date", "")).strip()
                title = str(item.get("title", "High Impact News")).strip()
                if not country or not date_str:
                    continue
                try:
                    dt = datetime.fromisoformat(date_str)
                    if dt.tzinfo is not None:
                        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
                    affected = {country}
                    if country == "USD":
                        affected.update({"XAU", "US30", "USOIL", "BTC", "ETH"})
                    parsed.append((dt, affected, title))
                except Exception:
                    continue

            if parsed:
                self._live_events = parsed
                self._last_fetch = now_mono
                return self._live_events
        except Exception as exc:
            log.debug(
                "Live economic calendar unavailable, using fallback schedule: %s", exc
            )

        self._last_fetch = now_mono
        return self._live_events

    @staticmethod
    def _events_for_month(now: datetime) -> List[Event]:
        year, month = now.year, now.month
        events: List[Event] = []

        def add(day: int, hour: int, minute: int, currencies: List[str]) -> None:
            try:
                events.append(
                    (datetime(year, month, day, hour, minute), set(currencies))
                )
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

        add(13, 12, 30, ["USD", "XAU", "US30"])  # CPI-style
        add(18, 18, 0, ["USD", "XAU", "US30"])  # FOMC-style
        add(12, 11, 45, ["EUR"])  # ECB-style
        add(12, 12, 30, ["EUR"])
        add(19, 11, 0, ["GBP"])  # BOE-style
        add(20, 3, 0, ["JPY"])  # BOJ-style

        for day in range(1, 29):  # oil inventories - Wednesdays
            try:
                if datetime(year, month, day).weekday() == 2:
                    add(day, 14, 30, ["USOIL", "USD"])
            except ValueError:
                pass
        return events

    def upcoming_events(
        self, symbol: str, now: Optional[datetime] = None, horizon_minutes: int = 120
    ) -> List[Dict[str, str]]:
        """Return upcoming high-impact events affecting ``symbol`` within ``horizon_minutes``."""
        now = now or utc_now()
        if now.tzinfo is not None:
            now = now.astimezone(timezone.utc).replace(tzinfo=None)
        currencies = self._catalog.currencies_of(symbol)
        if not currencies:
            return []
        live = self._fetch_live_calendar()
        results: List[Dict[str, str]] = []
        for when, affected, title in live:
            diff_min = (when - now).total_seconds() / 60.0
            if -self._window <= diff_min <= horizon_minutes and (currencies & affected):
                results.append(
                    {
                        "title": title,
                        "minutes_away": f"{diff_min:+.0f}m",
                        "time_utc": when.isoformat(),
                    }
                )
        return results

    def is_blackout(self, symbol: str, now: Optional[datetime] = None) -> bool:
        now = now or utc_now()
        if now.tzinfo is not None:
            now = now.astimezone(timezone.utc).replace(tzinfo=None)
        currencies = self._catalog.currencies_of(symbol)
        if not currencies:
            return False
        limit = timedelta(minutes=self._window).total_seconds()

        live = self._fetch_live_calendar()
        if live:
            return any(
                abs((now - when).total_seconds()) <= limit and (currencies & affected)
                for when, affected, _ in live
            )

        return any(
            abs((now - when).total_seconds()) <= limit and (currencies & affected)
            for when, affected in self._events_for_month(now)
        )
