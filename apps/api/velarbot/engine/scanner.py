"""Multi-strategy parallel HFT scanner - live calendar blackout + spread-aware RR + Bayesian pair weighting."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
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
from velarbot.strategies.indicators import atr as calc_atr
from velarbot.strategies.indicators import ema as calc_ema
from velarbot.strategies.indicators import mean_range
from velarbot.strategies.indicators import rsi as calc_rsi
from velarbot.strategies.registry import StrategyRegistry

log = logging.getLogger(__name__)


class Scanner:
    def __init__(
        self,
        client: MT5Client,
        feed: MarketDataFeed,
        catalog: SymbolCatalog,
        strategies: StrategyRegistry,
        strategy_config: StrategyConfigStore,
        news: NewsBlackoutFilter,
        fundamentals: FundamentalBiasModel,
        risk: RiskManager,
        market: MarketSettings,
        risk_settings: RiskSettings,
        learning=None,
        broker_utc_offset_hours: float = 2.0,
        ml_ensemble=None,
    ):
        self._client, self._feed, self._catalog = client, feed, catalog
        self._strategies, self._config = strategies, strategy_config
        self._news, self._fundamentals, self._risk = news, fundamentals, risk
        self._market, self._risk_cfg = market, risk_settings
        self._learning = learning
        self._broker_utc_offset_hours = float(broker_utc_offset_hours)
        self._ml_ensemble = ml_ensemble

    @property
    def feed(self) -> MarketDataFeed:
        return self._feed

    def _scan_symbol(
        self, symbol: str, cfg: dict, now: datetime, use_latest_only: bool
    ) -> Optional[Signal]:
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
            pair_weight = (
                self._learning.get_pair_weight(symbol)
                if hasattr(self._learning, "get_pair_weight")
                else 1.0
            )

            # Precompute M5 overextension & 20-bar range percentile to prevent buying tops / selling bottoms
            m5_close_last = float(df_m5["close"].iloc[-1])
            m5_ema20_last = float(calc_ema(df_m5["close"], 20).iloc[-1])
            m5_atr_last = float(calc_atr(df_m5, 14).iloc[-1])
            m5_rsi_last = float(calc_rsi(df_m5["close"], 14).iloc[-1])
            ext_atr = (
                ((m5_close_last - m5_ema20_last) / m5_atr_last)
                if m5_atr_last > 0
                else 0.0
            )
            hi20 = (
                float(df_m5["high"].iloc[-21:-1].max())
                if len(df_m5) >= 22
                else float(df_m5["high"].max())
            )
            lo20 = (
                float(df_m5["low"].iloc[-21:-1].min())
                if len(df_m5) >= 22
                else float(df_m5["low"].min())
            )
            pos20 = (m5_close_last - lo20) / max(hi20 - lo20, 1e-9)

            best_sig: Optional[Signal] = None
            best_score = -1.0
            for name, strategy in self._strategies.items():
                if not StrategyConfigStore.is_enabled(cfg, name, symbol):
                    continue
                df_signals = strategy.generate_signals_mtf(df_h1, df_m15, df_m5)
                rows = (
                    df_signals.iloc[[-1]]
                    if use_latest_only
                    else df_signals[df_signals["signal"] != 0].tail(3)
                )

                for idx, row in rows.iterrows():
                    sig_dir = int(row.get("signal", 0) or 0)
                    if sig_dir != 0 and name not in ("VWAPReversion", "SMC"):
                        # Hard Anti-Peak/Trough Guard: forensic post-mortem proved >=80% range entries lost -$28.30 vs +$51.06 below 80%!
                        is_orb_or_bo = name in (
                            "Breakout",
                            "DayTraderSkills",
                            "SqueezeMomentum",
                        )
                        max_ext = 1.45 if is_orb_or_bo else 1.05
                        if sig_dir == 1 and (
                            ext_atr > max_ext
                            or m5_rsi_last > 69.0
                            or (not is_orb_or_bo and pos20 >= 0.82)
                        ):
                            log.info(
                                "  %s %s: skipped BUY peak-chase (ext=%.2f ATR, pos20=%.0f%%, RSI=%.1f) - waiting for retracement",
                                symbol,
                                name,
                                ext_atr,
                                pos20 * 100,
                                m5_rsi_last,
                            )
                            continue
                        if sig_dir == -1 and (
                            ext_atr < -max_ext
                            or m5_rsi_last < 31.0
                            or (not is_orb_or_bo and pos20 <= 0.18)
                        ):
                            log.info(
                                "  %s %s: skipped SELL trough-chase (ext=%.2f ATR, pos20=%.0f%%, RSI=%.1f) - waiting for retracement",
                                symbol,
                                name,
                                ext_atr,
                                pos20 * 100,
                                m5_rsi_last,
                            )
                            continue
                    sig = self._evaluate(
                        symbol,
                        name,
                        idx,
                        row,
                        f_bias,
                        f_strength,
                        fund_weight,
                        min_score,
                        live_spread,
                        df_h1=df_h1,
                        df_m15=df_m15,
                        df_m5=df_m5,
                    )
                    if sig is not None:
                        # Cap raw RR contribution in scoring at 2.0 so inflated RR claims cannot hijack higher-winrate sniper setups
                        score = min(sig.rr, 2.0) * pair_weight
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
                futures = {
                    pool.submit(self._scan_symbol, sym, cfg, now, use_latest_only): sym
                    for sym in symbols
                }
                for fut in as_completed(futures):
                    sym = futures[fut]
                    sig = fut.result()
                    if sig:
                        candidates[sym] = sig

        # Sort highest weighted RR first so best pairs execute first under simultaneous trade limits
        if hasattr(self._learning, "get_pair_weight"):
            return sorted(
                candidates.values(),
                key=lambda s: s.rr * self._learning.get_pair_weight(s.symbol),
                reverse=True,
            )
        return list(candidates.values())

    # ------------------------------------------------------------ steps
    def _load_frames(self, symbol: str):
        bias_tf = getattr(self._market, "timeframe_bias", "H1") or "H1"
        struct_tf = getattr(self._market, "timeframe_structure", "M15") or "M15"
        entry_tf = getattr(self._market, "timeframe_entry", "M5") or "M5"
        df_h1 = self._feed.candles(symbol, bias_tf, 200)
        df_m15 = self._feed.candles(symbol, struct_tf, 300)
        df_m5 = self._feed.candles(symbol, entry_tf, 400)
        if len(df_m5) < 50 or len(df_m15) < 50 or len(df_h1) < 30:
            log.info("  %s: not enough bars", symbol)
            return None
        return df_h1, df_m15, df_m5

    def _bar_to_true_utc(self, bar_ts) -> datetime:
        """Convert broker-server-stamped MT5 bar timestamp (e.g. UTC+2) into true UTC."""
        if isinstance(bar_ts, datetime):
            naive = bar_ts.replace(tzinfo=None)
            return (naive - timedelta(hours=self._broker_utc_offset_hours)).replace(
                tzinfo=timezone.utc
            )
        return datetime.now(timezone.utc)

    def _passes_market_gates(
        self, symbol: str, df_m5: pd.DataFrame
    ) -> Tuple[bool, float]:
        utc_bar_dt = self._bar_to_true_utc(df_m5.index[-1])
        is_crypto = ("BTC" in symbol) or ("ETH" in symbol)
        allowed_hrs = (
            tuple(range(6, 21)) if is_crypto else self._market.allowed_hours_utc
        )
        if utc_bar_dt.hour not in allowed_hrs:
            log.info(
                "  %s: outside allowed UTC hours (bar_utc=%02d:%02d)",
                symbol,
                utc_bar_dt.hour,
                utc_bar_dt.minute,
            )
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
            if normal > 0 and live_spread > normal * max(
                self._market.max_spread_mult, 4.0
            ):
                log.info(
                    "  %s: extreme spread blowout (%.5f > 4x)", symbol, live_spread
                )
                return False, live_spread
        return True, live_spread

    def _evaluate(
        self,
        symbol,
        name,
        idx,
        row,
        f_bias,
        f_strength,
        fund_weight,
        min_score,
        live_spread: float = 0.0,
        df_h1=None,
        df_m15=None,
        df_m5=None,
    ):
        """Turn one strategy row into a Signal, factoring spread directly into effective RR."""
        if row.get("signal", 0) == 0:
            return None
        if pd.isna(row.get("stop_loss")) or pd.isna(row.get("take_profit")):
            return None

        direction = int(row["signal"])
        # Only hard-block multi-day Swing setups against very strong 20-hour currency drift;
        # for intraday ORB, VWAP reversion, SMC sweep, and M5 pullbacks, blend f_bias smoothly into effective_rr
        if (
            name == "Swing"
            and f_strength >= max(min_score, 0.55)
            and f_bias != 0
            and direction != f_bias
        ):
            return None

        entry, sl, tp = (
            float(row["entry_price"]),
            float(row["stop_loss"]),
            float(row["take_profit"]),
        )
        risk = abs(entry - sl)
        if risk <= 0:
            return None

        spread_r = (live_spread / risk) if live_spread > 0 else 0.0
        if spread_r > 0.40:
            log.info(
                "  %s: spread cost too high relative to SL (%.2fR)", symbol, spread_r
            )
            return None

        reward = abs(tp - entry)
        spread_adj_rr = (
            (reward - live_spread) / (risk + live_spread)
            if (risk + live_spread) > 0
            else 0.0
        )
        if spread_adj_rr < self._risk_cfg.min_rr:
            return None
        if f_bias == direction and f_strength > 0:
            effective_rr = spread_adj_rr * (1.0 + fund_weight * f_strength)
        elif f_bias != 0 and f_bias != direction and f_strength >= min_score:
            effective_rr = spread_adj_rr * max(
                0.85, 1.0 - 0.25 * fund_weight * f_strength
            )
        else:
            effective_rr = spread_adj_rr

        allowed, reason = self._risk.can_open_trade(
            symbol, direction, name, entry=entry, stop_loss=sl
        )
        if not allowed:
            log.info("  %s: risk blocked (%s)", symbol, reason)
            return None
        if self._risk.already_traded(symbol, name, idx):
            return None

        if self._learning is not None:
            # Always evaluate pre-trade learning & session cooldowns in TRUE UTC (never naive broker server time!)
            now_dt = (
                self._bar_to_true_utc(idx)
                if isinstance(idx, datetime)
                else datetime.now(timezone.utc)
            )
            edge_ok, edge_reason, _ = self._learning.evaluate_pre_trade_edge(
                symbol, name, now_dt=now_dt
            )
            if not edge_ok:
                log.info("  %s: AI learning gate blocked (%s)", symbol, edge_reason)
                return None

        if self._ml_ensemble is not None and df_m5 is not None:
            ml_ok, ml_diag = self._ml_ensemble.evaluate_signal(
                symbol=symbol,
                strategy=name,
                direction=direction,
                df_h1=df_h1,
                df_m15=df_m15,
                df_m5=df_m5,
                spread_r=spread_r,
            )
            if not ml_ok:
                log.info(
                    "  %s %s: %s",
                    symbol,
                    name,
                    ml_diag.get("reason", "ML Ensemble rejected"),
                )
                return None

        return Signal(
            symbol=symbol,
            strategy=name,
            direction=direction,
            entry_price=entry,
            stop_loss=sl,
            take_profit=tp,
            time=idx,
            rr=round(effective_rr, 2),
            fund_strength=round(f_strength, 3),
            spread=round(live_spread, 6),
            spread_r=round(spread_r, 3),
        )
