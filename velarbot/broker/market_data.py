"""Live candle access built on the MT5 gateway."""

from __future__ import annotations

from typing import Optional

import pandas as pd

from velarbot.broker.mt5_client import MT5Client
from velarbot.config.symbols import SymbolCatalog
from velarbot.strategies.indicators import atr


class MarketDataFeed:
    def __init__(self, client: MT5Client, catalog: SymbolCatalog):
        self._client = client
        self._catalog = catalog

    def candles(self, symbol: str, timeframe: str, bars: int = 400) -> pd.DataFrame:
        """OHLCV frame indexed by UTC datetime (volume = tick volume)."""
        broker_symbol = self._catalog.to_broker(symbol)
        rates = self._client.copy_rates(broker_symbol, timeframe, bars)
        if rates is None or len(rates) == 0:
            raise RuntimeError(f"No live data for {broker_symbol} {timeframe}: {self._client.last_error()}")
        df = pd.DataFrame(rates)
        df["datetime"] = pd.to_datetime(df["time"], unit="s")
        df = df.rename(columns={"tick_volume": "volume"}).set_index("datetime")
        return df[["open", "high", "low", "close", "volume"]]

    def closes(self, symbol: str, timeframe: str = "H1", bars: int = 40) -> Optional[pd.Series]:
        """Close series for the fundamental model; ``None`` when there is not enough data."""
        rates = self._client.copy_rates(self._catalog.to_broker(symbol), timeframe, bars)
        if rates is None or len(rates) < 15:
            return None
        return pd.DataFrame(rates)["close"]

    def latest_atr(self, symbol: str, timeframe: str = "M5", period: int = 14) -> Optional[float]:
        rates = self._client.copy_rates(self._catalog.to_broker(symbol), timeframe, period + 5)
        if rates is None or len(rates) < period:
            return None
        return float(atr(pd.DataFrame(rates), period).iloc[-1])
