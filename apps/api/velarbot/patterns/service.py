from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any, Iterable

import pandas as pd

from velarbot.broker.market_data import MarketDataFeed

from .models import PatternMatch
from .registry import PatternRegistry

log = logging.getLogger(__name__)


class PatternService:
    """Read-only pattern engine used by live monitoring, UI and future trade execution.

    It deliberately has no order/execution dependency. ``weight`` is carried on matches,
    currently defaults to 0.0, and therefore cannot affect Scanner/OrderExecutor.
    """

    def __init__(
        self,
        feed: MarketDataFeed,
        catalog,
        registry: PatternRegistry,
        timeframe: str = "M15",
        bars: int = 300,
        interval_sec: float = 5.0,
        state_store=None,
    ):
        self.feed = feed
        self.catalog = catalog
        self.registry = registry
        self.timeframe = timeframe
        self.bars = bars
        self.interval_sec = interval_sec
        self.state_store = state_store
        self._lock = threading.RLock()
        self._latest: dict[str, Any] = {}
        self._seen: set[str] = set()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    @staticmethod
    def _closed(df: pd.DataFrame) -> pd.DataFrame:
        # MT5 copy_rates_from_pos(..., 0, ...) includes the currently forming candle.
        # Remove it for all confirmation decisions. Historical backtests pass closed data.
        return df.iloc[:-1].copy() if len(df) > 1 else df.iloc[0:0].copy()

    def analyze(
        self, df: pd.DataFrame, include_developing: bool = True
    ) -> dict[str, Any]:
        closed = self._closed(df)
        matches: list[PatternMatch] = []
        for _, detector in self.registry.items():
            matches.extend(
                detector.detect(closed, include_developing=include_developing)
            )
        matches.sort(key=lambda x: (x.end_index, x.confidence))
        confirmed = [m for m in matches if m.status == "CONFIRMED"]
        developing = [m for m in matches if m.status == "DEVELOPING"]
        latest = confirmed[-1] if confirmed else None
        return {
            "closed_candles": len(closed),
            "patterns": [m.to_dict() for m in matches],
            "latest_confirmed": latest.to_dict() if latest else None,
            "latest_developing": developing[-1].to_dict() if developing else None,
        }

    def scan_symbol(
        self, symbol: str, timeframe: str | None = None, bars: int | None = None
    ) -> dict[str, Any]:
        tf = timeframe or self.timeframe
        n = bars or self.bars
        df = self.feed.candles(symbol, tf, n)
        result = self.analyze(df, include_developing=True)
        result.update(
            {
                "symbol": symbol,
                "timeframe": tf,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        return result

    def scan_once(self, symbols: Iterable[str] | None = None) -> dict[str, Any]:
        symbols = list(symbols or self.catalog.symbols)
        out: dict[str, Any] = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "timeframe": self.timeframe,
            "symbols": {},
            "new_detections": [],
        }
        for symbol in symbols:
            try:
                result = self.scan_symbol(symbol)
                out["symbols"][symbol] = result
                confirmed = result.get("latest_confirmed")
                if confirmed:
                    key = f"{symbol}:{self.timeframe}:{confirmed['pattern']}:{confirmed['confirmation_index']}"
                    if key not in self._seen:
                        self._seen.add(key)
                        out["new_detections"].append({"symbol": symbol, **confirmed})
            except Exception as exc:
                log.warning(
                    "Pattern scan failed for %s %s: %s", symbol, self.timeframe, exc
                )
                out["symbols"][symbol] = {
                    "symbol": symbol,
                    "timeframe": self.timeframe,
                    "error": str(exc),
                }
        with self._lock:
            self._latest = out
        if self.state_store is not None:
            try:
                self.state_store.set_value("patterns", out)
            except Exception:
                log.exception("Failed to publish pattern state")
        return out

    def latest(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._latest)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="pattern-monitor", daemon=True
        )
        self._thread.start()
        log.info(
            "Pattern monitor started: %s / %s",
            ", ".join(self.registry.names()),
            self.timeframe,
        )

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=max(1.0, self.interval_sec + 1))
        self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                snapshot = self.scan_once()
                for detection in snapshot.get("new_detections", []):
                    log.info(
                        "PATTERN CONFIRMED %s %s %s confidence=%s",
                        detection["symbol"],
                        detection["pattern"],
                        detection.get("direction"),
                        detection.get("confidence"),
                    )
            except Exception:
                log.exception("Pattern monitor cycle failed")
            self._stop.wait(self.interval_sec)
