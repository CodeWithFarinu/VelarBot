"""Multi-strategy scanner - news blackout + fundamental bias + configurable strategies."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Dict, List

import pandas as pd

from velarbot.broker.market_data import MarketDataFeed
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.clock import utc_now
from velarbot.config.settings import MarketSettings, RiskSettings
from velarbot.config.strategy_config import StrategyConfigStore
from velarbot.config.symbols import SymbolCatalog
from velarbot.domain.models import Signal
from velarbot.filters.fundamentals import FundamentalBiasModel
from velarbot.filters.news import NewsBlackoutFilter
from velarbot.risk.risk_manager import RiskManager
from velarbot.strategies.indicators import mean_range
from velarbot.strategies.registry import StrategyRegistry

log = logging.getLogger(__name__)


class Scanner:
    def __init__(self, client: MT5Client, feed: MarketDataFeed, catalog: SymbolCatalog,
                 strategies: StrategyRegistry, strategy_config: StrategyConfigStore,
                 news: NewsBlackoutFilter, fundamentals: FundamentalBiasModel, risk: RiskManager,
                 market: MarketSettings, risk_settings: RiskSettings, learning=None):
        self._client, self._feed, self._catalog = client, feed, catalog
        self._strategies, self._config = strategies, strategy_config
        self._news, self._fundamentals, self._risk = news, fundamentals, risk
        self._market, self._risk_cfg = market, risk_settings
        self._learning = learning

    @property
    def feed(self) -> MarketDataFeed:
        return self._feed

    def scan(self, use_latest_only: bool = True, live: bool = True) -> List[Signal]:
        if live and not self._client.ensure_connected():
            log.warning("Skipping scan - no MT5 connection")
            return []

        cfg = self._config.load()
        now = utc_now()
        candidates: Dict[str, Signal] = {}

        for symbol in self._catalog.symbols:
            try:
                if self._news.is_blackout(symbol, now):
                    log.info("  %s: blocked by news", symbol)
                    continue
                frames = self._load_frames(symbol)
                if frames is None:
                    continue
                df_h1, df_m15, df_m5 = frames
                if not self._passes_market_gates(symbol, df_m5):
                    continue

                f_bias, f_strength = self._fundamentals.bias(symbol)
                fund_weight = float(cfg.get("fundamental_weight", 0.35))
                min_score = float(cfg.get("min_regime_score", 0.15))

                found = False
                for name, strategy in self._strategies.items():
                    if not StrategyConfigStore.is_enabled(cfg, name, symbol):
                        continue
                    df_signals = strategy.generate_signals_mtf(df_h1, df_m15, df_m5)
                    rows = (df_signals.iloc[[-1]] if use_latest_only
                            else df_signals[df_signals["signal"] != 0].tail(3))

                    for idx, row in rows.iterrows():
                        sig = self._evaluate(symbol, name, idx, row, f_bias, f_strength, fund_weight, min_score)
                        if sig and (symbol not in candidates or sig.rr > candidates[symbol].rr):
                            candidates[symbol] = sig
                            found = True

                if not found:
                    log.info("  %s: scanned - no valid setup on latest bar", symbol)
            except Exception as exc:
                log.error("  Error scanning %s: %s", symbol, exc)

        return list(candidates.values())

    # ------------------------------------------------------------ steps
    def _load_frames(self, symbol: str):
        df_h1 = self._feed.candles(symbol, "H1", 200)
        df_m15 = self._feed.candles(symbol, "M15", 300)
        df_m5 = self._feed.candles(symbol, "M5", 400)
        if len(df_m5) < 50 or len(df_m15) < 50 or len(df_h1) < 30:
            log.info("  %s: not enough bars", symbol)
            return None
        return df_h1, df_m15, df_m5

    def _passes_market_gates(self, symbol: str, df_m5: pd.DataFrame) -> bool:
        if df_m5.index[-1].hour not in self._market.allowed_hours_utc:
            log.info("  %s: outside allowed hours", symbol)
            return False

        atr = mean_range(df_m5).iloc[-1]
        price = df_m5["close"].iloc[-1]
        if pd.isna(atr) or price <= 0 or (atr / price) < self._catalog.min_atr(symbol):
            log.info("  %s: ATR too low", symbol)
            return False

        tick = self._client.tick(self._catalog.to_broker(symbol))
        if tick:
            live_spread = abs(tick.ask - tick.bid)
            normal = self._catalog.spread(symbol, default=live_spread)
            if normal > 0 and live_spread > normal * self._market.max_spread_mult:
                log.info("  %s: spread too wide", symbol)
                return False
        return True

    def _evaluate(self, symbol, name, idx, row, f_bias, f_strength, fund_weight, min_score):
        """Turn one strategy row into a Signal, or None if any filter rejects it."""
        if row.get("signal", 0) == 0:
            return None
        if pd.isna(row.get("stop_loss")) or pd.isna(row.get("take_profit")):
            return None

        direction = int(row["signal"])
        if f_strength >= min_score and f_bias != 0 and direction != f_bias:
            return None  # fundamental filter

        entry, sl, tp = float(row["entry_price"]), float(row["stop_loss"]), float(row["take_profit"])
        risk = abs(entry - sl)
        if risk <= 0:
            return None
        rr = abs(tp - entry) / risk
        if rr < self._risk_cfg.min_rr:
            return None
        effective_rr = rr * (1.0 + fund_weight * f_strength) if (f_bias == direction and f_strength > 0) else rr

        allowed, reason = self._risk.can_open_trade(symbol, direction, name, entry=entry, stop_loss=sl)
        if not allowed:
            log.info("  %s: risk blocked (%s)", symbol, reason)
            return None
        if self._risk.already_traded(symbol, name, idx):
            return None

        if self._learning is not None:
            now_dt = idx if isinstance(idx, datetime) else datetime.utcnow()
            edge_ok, edge_reason, _ = self._learning.evaluate_pre_trade_edge(symbol, name, now_dt=now_dt)
            if not edge_ok:
                log.info("  %s: AI learning gate blocked (%s)", symbol, edge_reason)
                return None

        return Signal(symbol=symbol, strategy=name, direction=direction, entry_price=entry,
                      stop_loss=sl, take_profit=tp, time=idx, rr=round(effective_rr, 2),
                      fund_strength=round(f_strength, 3))
