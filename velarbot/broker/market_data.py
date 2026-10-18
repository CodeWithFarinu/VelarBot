"""Live candle feed – closed bars only (start_pos=1)."""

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
        broker_symbol = self._catalog.to_broker(symbol)
        # start_pos=1 drops the forming candle
        rates = self._client.copy_rates(broker_symbol, timeframe, bars, start_pos=1)
        if rates is None or len(rates) == 0:
            raise RuntimeError(f"No live data for {broker_symbol} {timeframe}: {self._client.last_error()}")
        df = pd.DataFrame(rates)
        df["datetime"] = pd.to_datetime(df["time"], unit="s")
        df = df.rename(columns={"tick_volume": "volume"}).set_index("datetime")
        return df[["open", "high", "low", "close", "volume"]]

    def closes(self, symbol: str, timeframe: str = "H1", bars: int = 40) -> Optional[pd.Series]:
        rates = self._client.copy_rates(self._catalog.to_broker(symbol), timeframe, bars, start_pos=1)
        if rates is None or len(rates) < 15:
            return None
        return pd.DataFrame(rates)["close"]

    def latest_atr(self, symbol: str, timeframe: str = "M5", period: int = 14) -> Optional[float]:
        rates = self._client.copy_rates(
            self._catalog.to_broker(symbol), timeframe, period + 5, start_pos=1
        )
        if rates is None or len(rates) < period:
            return None
        return float(atr(pd.DataFrame(rates), period).iloc[-1])
