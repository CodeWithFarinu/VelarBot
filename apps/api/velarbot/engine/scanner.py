"""Multi-strategy parallel HFT scanner - live calendar blackout + spread-aware RR + Bayesian pair weighting."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Dict, List, Optional, Tuple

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

    def _scan_symbol(self, symbol: str, cfg: dict, now: datetime, use_latest_only: bool) -> Optional[Signal]:
        try:
            if self._news.is_blackout(symbol, now):
                log.info("  %s: blocked by news", symbol)
                return None
            frames = self._load_frames(symbol)
            if frames is None:
                return None
            df_h1, df_m15, df_m5 = frames
            ok_gate, live_spread = self._passes_market_gates(symbol, df_m5)
            if not ok_gate:
                return None

            f_bias, f_strength = self._fundamentals.bias(symbol)
            fund_weight = float(cfg.get("fundamental_weight", 0.35))
            min_score = float(cfg.get("min_regime_score", 0.15))
            pair_weight = self._learning.get_pair_weight(symbol) if hasattr(self._learning, "get_pair_weight") else 1.0

            best_sig: Optional[Signal] = None
            best_score = -1.0
            for name, strategy in self._strategies.items():
                if not StrategyConfigStore.is_enabled(cfg, name, symbol):
                    continue
                df_signals = strategy.generate_signals_mtf(df_h1, df_m15, df_m5)
                rows = (df_signals.iloc[[-1]] if use_latest_only
                        else df_signals[df_signals["signal"] != 0].tail(3))

                for idx, row in rows.iterrows():
                    sig = self._evaluate(symbol, name, idx, row, f_bias, f_strength, fund_weight, min_score, live_spread)
                    if sig is not None:
                        score = sig.rr * pair_weight
                        if score > best_score:
                            best_score = score
                            best_sig = sig

            if best_sig is None:
                log.info("  %s: scanned - no valid setup on latest bar", symbol)
            return best_sig
        except Exception as exc:
            log.error("  Error scanning %s: %s", symbol, exc)
            return None

    def scan(self, use_latest_only: bool = True, live: bool = True) -> List[Signal]:
        if live and not self._client.ensure_connected():
            log.warning("Skipping scan - no MT5 connection")
            return []

        cfg = self._config.load()
        now = utc_now()
        candidates: Dict[str, Signal] = {}

        symbols = list(self._catalog.symbols)
        if len(symbols) <= 1:
            for sym in symbols:
                sig = self._scan_symbol(sym, cfg, now, use_latest_only)
                if sig:
                    candidates[sym] = sig
        else:
            with ThreadPoolExecutor(max_workers=min(6, len(symbols))) as pool:
                futures = {pool.submit(self._scan_symbol, sym, cfg, now, use_latest_only): sym for sym in symbols}
                for fut in as_completed(futures):
                    sym = futures[fut]
                    sig = fut.result()
                    if sig:
                        candidates[sym] = sig

        # Sort highest weighted RR first so best pairs execute first under simultaneous trade limits
        if hasattr(self._learning, "get_pair_weight"):
            return sorted(candidates.values(), key=lambda s: s.rr * self._learning.get_pair_weight(s.symbol), reverse=True)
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

    def _passes_market_gates(self, symbol: str, df_m5: pd.DataFrame) -> Tuple[bool, float]:
        if df_m5.index[-1].hour not in self._market.allowed_hours_utc:
            log.info("  %s: outside allowed hours", symbol)
            return False, 0.0

        atr = mean_range(df_m5).iloc[-1]
        price = df_m5["close"].iloc[-1]
        if pd.isna(atr) or price <= 0 or (atr / price) < self._catalog.min_atr(symbol):
            log.info("  %s: ATR too low", symbol)
            return False, 0.0

        live_spread = 0.0
        tick = self._client.tick(self._catalog.to_broker(symbol))
        if tick:
            live_spread = abs(tick.ask - tick.bid)
            normal = self._catalog.spread(symbol, default=live_spread)
            # Only hard-block extreme spread blowouts (> 4.0x normal); moderate spreads are evaluated via spread_r in _evaluate
            if normal > 0 and live_spread > normal * max(self._market.max_spread_mult, 4.0):
                log.info("  %s: extreme spread blowout (%.5f > 4x)", symbol, live_spread)
                return False, live_spread
        return True, live_spread

    def _evaluate(self, symbol, name, idx, row, f_bias, f_strength, fund_weight, min_score, live_spread: float = 0.0):
        """Turn one strategy row into a Signal, factoring spread directly into effective RR."""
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

        spread_r = (live_spread / risk) if live_spread > 0 else 0.0
        if spread_r > 0.40:
            log.info("  %s: spread cost too high relative to SL (%.2fR)", symbol, spread_r)
            return None

        reward = abs(tp - entry)
        spread_adj_rr = (reward - live_spread) / (risk + live_spread) if (risk + live_spread) > 0 else 0.0
        if spread_adj_rr < self._risk_cfg.min_rr:
            return None
        effective_rr = spread_adj_rr * (1.0 + fund_weight * f_strength) if (f_bias == direction and f_strength > 0) else spread_adj_rr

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
                      fund_strength=round(f_strength, 3), spread=round(live_spread, 6),
                      spread_r=round(spread_r, 3))
