"""Live + historical candle feed.

Live bars use ``copy_rates_from_pos`` (closed bars via start_pos=1 by default).
Historical research uses ``copy_rates_range`` with optional chunking.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

import pandas as pd

from velarbot.broker.history_vault import HistoryVault
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.symbols import SymbolCatalog
from velarbot.strategies.indicators import atr

log = logging.getLogger(__name__)


def _rates_to_df(rates) -> pd.DataFrame:
    if rates is None or len(rates) == 0:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    df = pd.DataFrame(rates)
    df["datetime"] = pd.to_datetime(df["time"], unit="s")
    vol_col = "tick_volume" if "tick_volume" in df.columns else "volume"
    if vol_col not in df.columns:
        df["volume"] = 0.0
    else:
        df = df.rename(columns={vol_col: "volume"})
    df = df.set_index("datetime").sort_index()
    # drop duplicate timestamps if any
    df = df[~df.index.duplicated(keep="last")]
    return df[["open", "high", "low", "close", "volume"]]


class MarketDataFeed:
    _TF_SECONDS = {
        "M1": 60,
        "M5": 300,
        "M15": 900,
        "M30": 1800,
        "H1": 3600,
        "H4": 14400,
        "D1": 86400,
        "W1": 604800,
    }

    def __init__(
        self,
        client: MT5Client,
        catalog: SymbolCatalog,
        vault: Optional[HistoryVault] = None,
    ):
        self._client = client
        self._catalog = catalog
        self._vault = vault
        self._cache_lock = threading.Lock()
        self._candle_cache: Dict[
            Tuple[str, str, int, int], Tuple[int, float, pd.DataFrame]
        ] = {}

    def clear_cache(self) -> None:
        with self._cache_lock:
            self._candle_cache.clear()

    def _resolve(self, symbol: str, broker_symbol: bool) -> str:
        return symbol if broker_symbol else self._catalog.to_broker(symbol)

    def _cache_ttl(self, timeframe: str) -> float:
        tf = timeframe.upper()
        if tf in ("H1", "H4", "D1", "W1"):
            return 90.0
        if tf in ("M15", "M30"):
            return 30.0
        if tf == "M5":
            return 20.0
        return 0.0

    def candles(
        self,
        symbol: str,
        timeframe: str,
        bars: int = 400,
        broker_symbol: bool = False,
        start_pos: int = 1,
        use_cache: bool = True,
    ) -> pd.DataFrame:
        """Latest ``bars`` candles. Use ``broker_symbol=True`` when the name comes from MT5."""
        requested = self._resolve(symbol, broker_symbol)
        tf_upper = timeframe.upper()
        tf_sec = self._TF_SECONDS.get(tf_upper, 0)
        ttl = (
            self._cache_ttl(tf_upper)
            if (use_cache and start_pos >= 1 and tf_sec > 0)
            else 0.0
        )
        now_wall = time.time()
        bucket = int(now_wall // tf_sec) if tf_sec > 0 else 0
        key = (requested, tf_upper, int(bars), int(start_pos))

        if ttl > 0:
            now_mono = time.monotonic()
            with self._cache_lock:
                cached = self._candle_cache.get(key)
                if cached is not None:
                    c_bucket, c_expires, c_df = cached
                    if c_bucket == bucket and now_mono < c_expires:
                        return c_df

        rates = self._client.copy_rates(requested, timeframe, bars, start_pos=start_pos)
        if rates is None or len(rates) == 0:
            raise RuntimeError(
                f"No live data for {requested} {timeframe}: {self._client.last_error()}"
            )
        df = _rates_to_df(rates)

        if ttl > 0 and tf_sec > 0 and (now_wall % tf_sec) >= 3.0:
            with self._cache_lock:
                self._candle_cache[key] = (bucket, time.monotonic() + ttl, df)
        return df

    def candles_range(
        self,
        symbol: str,
        timeframe: str,
        date_from: datetime,
        date_to: datetime,
        broker_symbol: bool = False,
        chunk_days: int = 90,
    ) -> pd.DataFrame:
        """OHLCV between two datetimes (inclusive). Default assumes MT5 broker symbol names."""
        requested = self._resolve(symbol, broker_symbol)
        if date_from.tzinfo is None:
            date_from = date_from.replace(tzinfo=timezone.utc)
        if date_to.tzinfo is None:
            date_to = date_to.replace(tzinfo=timezone.utc)
        rates = self._client.copy_rates_range(
            requested, timeframe, date_from, date_to, chunk_days=chunk_days
        )
        df = _rates_to_df(rates)
        if df.empty:
            raise RuntimeError(
                f"No historical data for {requested} {timeframe} "
                f"[{date_from.date()} → {date_to.date()}]: {self._client.last_error()}"
            )
        return df

    def candles_deep(
        self,
        symbol: str,
        timeframe: str,
        since_year: int = 2020,
        max_bars: int = 500_000,
        broker_symbol: bool = False,
    ) -> pd.DataFrame:
        """Fetch maximum multi-year history back to ``since_year`` and persist in HistoryVault."""
        requested = self._resolve(symbol, broker_symbol)
        clean = self._catalog.to_internal(requested)
        rates = None
        try:
            rates = self._client.copy_rates_deep(
                requested, timeframe.upper(), since_year=since_year, max_bars=max_bars
            )
        except Exception as exc:
            log.debug(
                "copy_rates_deep fallback to vault (%s %s): %s",
                requested,
                timeframe,
                exc,
            )
        if self._vault is not None:
            return self._vault.merge_rates(clean, timeframe.upper(), rates)
        return _rates_to_df(rates)

    def closes(
        self, symbol: str, timeframe: str = "H1", bars: int = 40
    ) -> Optional[pd.Series]:
        try:
            rates = self._client.copy_rates(
                self._catalog.to_broker(symbol), timeframe, bars, start_pos=1
            )
            if rates is None or len(rates) < 15:
                return None
            return pd.DataFrame(rates)["close"]
        except Exception as e:
            log.debug("closes failed for %s: %s", symbol, e)
            return None

    def latest_atr(
        self, symbol: str, timeframe: str = "M5", period: int = 14
    ) -> Optional[float]:
        try:
            rates = self._client.copy_rates(
                self._catalog.to_broker(symbol), timeframe, period + 5, start_pos=1
            )
            if rates is None or len(rates) < period:
                return None
            return float(atr(pd.DataFrame(rates), period).iloc[-1])
        except Exception as e:
            log.debug("latest_atr failed for %s: %s", symbol, e)
            return None
