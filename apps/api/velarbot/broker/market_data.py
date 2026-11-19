"""Live + historical candle feed.

Live bars use ``copy_rates_from_pos`` (closed bars via start_pos=1 by default).
Historical research uses ``copy_rates_range`` with optional chunking.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

import pandas as pd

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
    def __init__(self, client: MT5Client, catalog: SymbolCatalog):
        self._client = client
        self._catalog = catalog

    def _resolve(self, symbol: str, broker_symbol: bool) -> str:
        return symbol if broker_symbol else self._catalog.to_broker(symbol)

    def candles(
        self,
        symbol: str,
        timeframe: str,
        bars: int = 400,
        broker_symbol: bool = False,
        start_pos: int = 1,
    ) -> pd.DataFrame:
        """Latest ``bars`` candles. Use ``broker_symbol=True`` when the name comes from MT5."""
        requested = self._resolve(symbol, broker_symbol)
        rates = self._client.copy_rates(requested, timeframe, bars, start_pos=start_pos)
        if rates is None or len(rates) == 0:
            raise RuntimeError(
                f"No live data for {requested} {timeframe}: {self._client.last_error()}"
            )
        return _rates_to_df(rates)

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

    def closes(self, symbol: str, timeframe: str = "H1", bars: int = 40) -> Optional[pd.Series]:
        try:
            rates = self._client.copy_rates(self._catalog.to_broker(symbol), timeframe, bars, start_pos=1)
            if rates is None or len(rates) < 15:
                return None
            return pd.DataFrame(rates)["close"]
        except Exception as e:
            log.debug("closes failed for %s: %s", symbol, e)
            return None

    def latest_atr(self, symbol: str, timeframe: str = "M5", period: int = 14) -> Optional[float]:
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