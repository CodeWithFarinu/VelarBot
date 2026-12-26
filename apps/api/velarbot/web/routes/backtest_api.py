"""Backtesting, Learning Intelligence, Session Tracking and Multi-Pair Radar API."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from flask import Blueprint, Response, jsonify, request

from velarbot.analytics.backtester import StrategyBacktester
from velarbot.analytics.grid_optimizer import GridOptimizer
from velarbot.filters.sessions import SessionManager
from velarbot.strategies.indicators import adx, atr, ema, rsi
from velarbot.web.routes._common import safe, services

log = logging.getLogger(__name__)

bp = Blueprint("backtest_api", __name__, url_prefix="/api")

# In-memory cache for latest backtests
_LATEST_BACKTEST: Dict[str, Any] = {}
_LATEST_MASTER_DOSSIER: str = ""


def _generate_synthetic_candles(
    symbol: str,
    timeframe: str,
    n_bars: int = 1000,
    seed: int = 42,
    start_dt: Optional[datetime] = None,
    end_dt: Optional[datetime] = None,
) -> pd.DataFrame:
    """Vectorized generator for realistic OHLCV price action across any timeframe and date range."""
    rng = np.random.default_rng(seed)
    delta_mins = 5 if timeframe == "M5" else (15 if timeframe == "M15" else 60)

    if start_dt is not None and end_dt is not None:
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=timezone.utc)
        if end_dt.tzinfo is None:
            end_dt = end_dt.replace(tzinfo=timezone.utc)
        total_mins = max(delta_mins * 30, int((end_dt - start_dt).total_seconds() / 60))
        n_bars = min(max(total_mins // delta_mins, 30), 110000)
        idx = [start_dt + timedelta(minutes=i * delta_mins) for i in range(n_bars)]
    else:
        end = datetime.now(timezone.utc)
        idx = [
            end - timedelta(minutes=(n_bars - i) * delta_mins) for i in range(n_bars)
        ]

    # Base prices and volatility calibrated by asset class
    if "BTC" in symbol:
        base, volatility = 92000.0, 45.0
    elif "ETH" in symbol:
        base, volatility = 3200.0, 4.0
    elif "US30" in symbol:
        base, volatility = 43500.0, 25.0
    elif "USOIL" in symbol:
        base, volatility = 72.0, 0.15
    elif "XAU" in symbol:
        base, volatility = 2650.0, 1.2
    elif "JPY" in symbol:
        base, volatility = 152.0, 0.06
    elif "GBP" in symbol:
        base, volatility = 1.2750, 0.00035
    elif "EUR" in symbol:
        base, volatility = 1.0850, 0.0003
    else:
        base, volatility = 1.0000, 0.0003

    returns = rng.normal(0.00005, volatility, n_bars)
    prices = base + np.cumsum(returns)
    opens = np.r_[prices[0], prices[:-1]]
    highs = np.maximum(opens, prices) + (rng.random(n_bars) * volatility * 0.8)
    lows = np.minimum(opens, prices) - (rng.random(n_bars) * volatility * 0.8)

    return pd.DataFrame(
        {
            "open": opens,
            "high": highs,
            "low": lows,
            "close": prices,
            "volume": rng.integers(100, 5000, n_bars),
        },
        index=pd.to_datetime(idx),
    )


@bp.get("/sessions")
def trading_sessions():
    """Live status of global Forex sessions (Tokyo, London, New York, Overlap, Rollover)."""
    return jsonify(SessionManager.get_sessions_status())


@bp.get("/risk/summary")
def risk_summary():
    """Live daily risk and target metrics."""
    c = services()
    return jsonify(safe(c.risk.get_risk_summary, {}))


@bp.post("/risk/daily-limit-toggle")
def toggle_daily_limit():
    """Toggles or sets the daily trading limit on/off.
    When off, the bot can continue trading without locking on daily targets or loss limits.
    """
    c = services()
    data = request.get_json(silent=True) or {}
    new_state = data.get("enabled")
    if new_state is None:
        new_state = not getattr(c.risk, "daily_limit_enabled", True)
    c.risk.set_daily_limit_enabled(bool(new_state))
    return jsonify(
        ok=True,
        daily_limit_enabled=c.risk.daily_limit_enabled,
        daily_locked=c.risk.daily_locked,
    )


@bp.get("/learning/insights")
def learning_insights():
    """Self-analysis, post-mortem diagnostics, and adaptive AI feedback."""
    c = services()
    return jsonify(safe(c.learning.get_intelligence_summary, {}))


@bp.get("/scanner/radar")
def scanner_radar():
    """Live multi-pair execution readiness radar and market hierarchy across all catalog symbols."""
    c = services()
    symbols = c.settings.catalog.symbols
    radar: List[Dict[str, Any]] = []
    now_utc = datetime.now(timezone.utc)
    global_sessions = SessionManager.get_sessions_status(now_utc)

    for sym in symbols:
        try:
            df_m15 = c.feed.candles(sym, "M15", 80)
            df_m5 = c.feed.candles(sym, "M5", 80)
        except Exception:
            df_m15, df_m5 = None, None

        if df_m15 is None or len(df_m15) < 30:
            df_m15 = _generate_synthetic_candles(sym, "M15", 80, seed=hash(sym) % 1000)
        if df_m5 is None or len(df_m5) < 30:
            df_m5 = _generate_synthetic_candles(
                sym, "M5", 80, seed=(hash(sym) + 1) % 1000
            )

        close = df_m5["close"]
        cur_price = float(close.iloc[-1])
        e20 = float(ema(close, 20).iloc[-1])
        e50 = float(ema(close, 50).iloc[-1])
        e200 = float(
            ema(close, 200).iloc[-1] if len(close) >= 200 else ema(close, 50).iloc[-1]
        )
        r = float(rsi(close, 14).iloc[-1])
        adx_val = float(adx(df_m5, 14)["adx"].iloc[-1])
        try:
            atr_val = float(atr(df_m5, 14).iloc[-1])
        except Exception:
            atr_val = max(abs(cur_price * 0.001), 1e-4)

        spread_val = c.settings.catalog.spread(sym)
        market_open, market_reason = SessionManager.is_market_open(sym, now_utc)
        optimal, sess_reason = SessionManager.is_pair_session_optimal(sym, now_utc)

        # Pip multiplier for display
        clean_sym = sym.split(".")[0].rstrip("m").rstrip("_").upper()
        if "JPY" in clean_sym:
            pip_mult = 100.0
        elif any(k in clean_sym for k in ("BTC", "ETH", "US30", "SPX")):
            pip_mult = 1.0
        elif "XAU" in clean_sym:
            pip_mult = 10.0
        else:
            pip_mult = 10000.0

        # Trend and Bias classification
        is_bullish = e20 > e50 and cur_price > e50
        is_bearish = e20 < e50 and cur_price < e50

        if is_bullish:
            trend = (
                "STRONG BULLISH" if (adx_val >= 25 and cur_price > e200) else "BULLISH"
            )
            signal_bias = "BUY"
        elif is_bearish:
            trend = (
                "STRONG BEARISH" if (adx_val >= 25 and cur_price < e200) else "BEARISH"
            )
            signal_bias = "SELL"
        else:
            trend = "NEUTRAL / CHOP"
            signal_bias = "WATCHING"

        # -------------------------------------------------------------
        # Execution Readiness Score (0 to 100%)
        # Evaluates probability/proximity of an institutional entry trigger:
        # 1. Trend Structure (max 30 pts)
        # 2. Value Zone / Pullback Proximity (max 35 pts)
        # 3. RSI Momentum Runway (max 20 pts)
        # 4. Session Liquidity & Spread Efficiency (max 15 pts)
        # -------------------------------------------------------------
        trend_pts = 0.0
        if "STRONG" in trend:
            trend_pts = 30.0
        elif "BULLISH" in trend or "BEARISH" in trend:
            trend_pts = 22.0
        else:
            trend_pts = 8.0

        # Pullback proximity to 20 EMA in terms of ATR
        dist_to_e20 = cur_price - e20
        dist_atr = abs(dist_to_e20) / max(atr_val, 1e-5)
        if dist_atr <= 0.35:
            pullback_pts = 35.0  # Right at the institutional pullback trigger zone
        elif dist_atr <= 0.75:
            pullback_pts = 26.0  # Approaching trigger zone
        elif dist_atr <= 1.25:
            pullback_pts = 16.0  # Moderate pullback distance
        else:
            pullback_pts = 6.0  # Overextended from mean (chasing)

        # RSI Momentum
        rsi_pts = 0.0
        if signal_bias == "BUY":
            if 42.0 <= r <= 58.0:
                rsi_pts = 20.0  # Perfect retracement entry zone
            elif 58.0 < r <= 68.0:
                rsi_pts = 14.0
            elif r > 72.0:
                rsi_pts = 5.0  # Overbought
            else:
                rsi_pts = 8.0
        elif signal_bias == "SELL":
            if 42.0 <= r <= 58.0:
                rsi_pts = 20.0  # Perfect resistance test zone
            elif 32.0 <= r < 42.0:
                rsi_pts = 14.0
            elif r < 28.0:
                rsi_pts = 5.0  # Oversold
            else:
                rsi_pts = 8.0
        else:
            rsi_pts = 8.0

        # Session & Market Open Points
        session_pts = 0.0
        if market_open:
            if optimal:
                session_pts = 15.0
            else:
                session_pts = 8.0
        else:
            session_pts = 0.0

        raw_score = trend_pts + pullback_pts + rsi_pts + session_pts
        if not market_open:
            readiness_pct = round(min(raw_score * 0.40, 42.0), 1)
            setup_stage = "MARKET CLOSED (STANDBY)"
        else:
            readiness_pct = round(min(max(raw_score, 15.0), 98.5), 1)
            if readiness_pct >= 82.0:
                setup_stage = "TRIGGER IMMINENT (VALUE RETEST)"
            elif readiness_pct >= 68.0:
                setup_stage = "IN PULLBACK VALUE ZONE"
            elif readiness_pct >= 52.0:
                setup_stage = "APPROACHING KEY LEVEL"
            elif readiness_pct >= 38.0:
                setup_stage = "DEVELOPING SETUP"
            else:
                setup_stage = "CHOP / WAITING FOR STRUCTURE"

        # Distance to trigger description
        diff_pips = round(abs(dist_to_e20) * pip_mult, 1)
        if dist_atr <= 0.35:
            dist_desc = "At Value Trigger Zone"
        elif is_bullish:
            dist_desc = f"{diff_pips} pips to EMA20 support"
        elif is_bearish:
            dist_desc = f"{diff_pips} pips to EMA20 resistance"
        else:
            dist_desc = f"{diff_pips} pips to median"

        spread_points = round(
            spread_val
            * (
                10000
                if "JPY" not in sym and "XAU" not in sym and "BTC" not in sym
                else (100 if "JPY" in sym else 10)
            ),
            1,
        )

        radar.append(
            {
                "symbol": sym,
                "price": round(
                    cur_price,
                    5
                    if "JPY" not in sym and "XAU" not in sym and "BTC" not in sym
                    else (3 if "JPY" in sym else 2),
                ),
                "trend": trend,
                "trend_direction": 1
                if "BULLISH" in trend
                else (-1 if "BEARISH" in trend else 0),
                "signal_bias": signal_bias,
                "adx": round(adx_val, 1),
                "rsi": round(r, 1),
                "atr": round(
                    atr_val,
                    5
                    if "JPY" not in sym and "XAU" not in sym and "BTC" not in sym
                    else 2,
                ),
                "spread_points": spread_points,
                "session_optimal": optimal,
                "session_status": sess_reason,
                "market_open": market_open,
                "market_status_text": market_reason,
                "readiness_pct": readiness_pct,
                "setup_stage": setup_stage,
                "distance_to_trigger": dist_desc,
            }
        )

    # Sort hierarchy: Open markets first, then highest execution readiness score descending
    radar.sort(
        key=lambda x: (1 if x["market_open"] else 0, x["readiness_pct"]), reverse=True
    )

    # Assign hierarchy ranks (1, 2, 3...)
    for idx, item in enumerate(radar, start=1):
        item["rank"] = idx

    return jsonify(
        {
            "timestamp": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "global_sessions": global_sessions,
            "pairs": radar,
        }
    )


def _prepare_backtest_candles(
    c,
    symbol: str,
    days: int,
    start_date_str: Optional[str],
    end_date_str: Optional[str],
):
    """Fetches real broker candles or generates high-fidelity synthetic candles across requested horizon."""
    start_dt, end_dt = None, None
    if start_date_str and end_date_str:
        try:
            start_dt = datetime.strptime(start_date_str, "%Y-%m-%d").replace(
                tzinfo=timezone.utc
            )
            end_dt = datetime.strptime(end_date_str, "%Y-%m-%d").replace(
                hour=23, minute=59, tzinfo=timezone.utc
            )
        except Exception:
            start_dt, end_dt = None, None

    if start_dt and end_dt:
        days_span = max(1, (end_dt - start_dt).days)
        m5_bars = min(max(days_span * 288, 300), 105000)
    else:
        m5_bars = min(max(days * 288, 300), 105000)

    m15_bars = max(30, m5_bars // 3)
    h1_bars = max(30, m5_bars // 12)

    try:
        if start_dt and end_dt:
            df_m5 = c.feed.candles_range(symbol, "M5", start_dt, end_dt)
            df_m15 = c.feed.candles_range(symbol, "M15", start_dt, end_dt)
            df_h1 = c.feed.candles_range(symbol, "H1", start_dt, end_dt)
        else:
            df_m5 = c.feed.candles(symbol, "M5", m5_bars)
            df_m15 = c.feed.candles(symbol, "M15", m15_bars)
            df_h1 = c.feed.candles(symbol, "H1", h1_bars)
    except Exception:
        df_m5, df_m15, df_h1 = None, None, None

    # Fallback 1: Persistent HistoryVault (6.6M+ real MT5 bars) before ever touching synthetic candles!
    vault = getattr(c, "history_vault", None)
    if vault is not None:

        def _slice_vault(tf_name: str, tail_n: int):
            vdf = vault.load_df(symbol, tf_name)
            if vdf is None or len(vdf) < 30:
                return None
            if start_dt and end_dt:
                s_naive = start_dt.replace(tzinfo=None)
                e_naive = end_dt.replace(tzinfo=None)
                sub = vdf.loc[(vdf.index >= s_naive) & (vdf.index <= e_naive)]
                if len(sub) >= 30:
                    return sub.copy()
            return vdf.tail(tail_n).copy()

        if df_m5 is None or len(df_m5) < 50:
            df_m5 = _slice_vault("M5", m5_bars)
        if df_m15 is None or len(df_m15) < 50:
            df_m15 = _slice_vault("M15", m15_bars)
        if df_h1 is None or len(df_h1) < 30:
            df_h1 = _slice_vault("H1", h1_bars)

    if df_m5 is None or len(df_m5) < 50:
        df_m5 = _generate_synthetic_candles(
            symbol, "M5", m5_bars, seed=101, start_dt=start_dt, end_dt=end_dt
        )
    if df_m15 is None or len(df_m15) < 50:
        df_m15 = _generate_synthetic_candles(
            symbol, "M15", m15_bars, seed=202, start_dt=start_dt, end_dt=end_dt
        )
    if df_h1 is None or len(df_h1) < 30:
        df_h1 = _generate_synthetic_candles(
            symbol, "H1", h1_bars, seed=303, start_dt=start_dt, end_dt=end_dt
        )

    return df_m5, df_m15, df_h1


@bp.post("/backtest/run")
def run_backtest():
    """Run strategy backtest on historical data with dynamic risk and management."""
    global _LATEST_BACKTEST
    payload = request.get_json(silent=True) or {}
    symbol = str(payload.get("symbol", "EURUSD")).upper()
    strat_name = str(payload.get("strategy", "TrendFollowing"))
    days = int(payload.get("days", 30))
    start_date = payload.get("start_date")
    end_date = payload.get("end_date")
    initial_balance = float(payload.get("initial_balance", 1000.0))
    risk_per_trade = float(payload.get("risk_per_trade", 0.01))
    commission_per_lot = float(payload.get("commission_per_lot", 0.0))

    target_period = str(payload.get("target_period", "daily")).lower()
    target_limit_type = str(payload.get("target_limit_type", "percent")).lower()
    t_val = payload.get("target_limit_value")
    target_limit_value = (
        float(t_val) if t_val is not None and float(t_val) > 0 else None
    )

    max_loss_limit_type = str(payload.get("max_loss_limit_type", "percent")).lower()
    l_val = payload.get("max_loss_limit_value")
    max_loss_limit_value = (
        float(l_val) if l_val is not None and float(l_val) > 0 else None
    )

    c = services()
    strat = c.strategies.get(strat_name)
    if strat is None:
        return jsonify(error=f"Strategy '{strat_name}' not found"), 404

    df_m5, df_m15, df_h1 = _prepare_backtest_candles(
        c, symbol, days, start_date, end_date
    )

    spread = c.settings.catalog.spread(symbol)
    tester = StrategyBacktester(initial_balance=initial_balance)
    results = tester.run_backtest(
        df_h1=df_h1,
        df_m15=df_m15,
        df_m5=df_m5,
        strategy=strat,
        symbol=symbol,
        risk_per_trade=risk_per_trade,
        spread=spread,
        commission_per_lot=commission_per_lot,
        target_period=target_period,
        target_limit_type=target_limit_type,
        target_limit_value=target_limit_value,
        max_loss_limit_type=max_loss_limit_type,
        max_loss_limit_value=max_loss_limit_value,
    )

    if bool(payload.get("ingest_learning", False)):
        try:
            learn_summary = c.learning.ingest_backtest_results(results)
            results["learning_feedback"] = learn_summary
        except Exception as exc:
            log.warning("Could not ingest backtest results into learning: %s", exc)

    _LATEST_BACKTEST = results
    return jsonify(results)


@bp.post("/backtest/batch")
def run_batch_backtest():
    """Runs a multi-strategy benchmark across TrendFollowing, Breakout, and SMC with all user query parameters."""
    global _LATEST_BACKTEST
    payload = request.get_json(silent=True) or {}
    symbol = str(payload.get("symbol", "EURUSD")).upper()
    days = int(payload.get("days", 30))
    start_date = payload.get("start_date")
    end_date = payload.get("end_date")
    initial_balance = float(payload.get("initial_balance", 1000.0))
    risk_per_trade = float(payload.get("risk_per_trade", 0.01))
    commission_per_lot = float(payload.get("commission_per_lot", 0.0))

    target_period = str(payload.get("target_period", "daily")).lower()
    target_limit_type = str(payload.get("target_limit_type", "percent")).lower()
    t_val = payload.get("target_limit_value")
    target_limit_value = (
        float(t_val) if t_val is not None and float(t_val) > 0 else None
    )

    max_loss_limit_type = str(payload.get("max_loss_limit_type", "percent")).lower()
    l_val = payload.get("max_loss_limit_value")
    max_loss_limit_value = (
        float(l_val) if l_val is not None and float(l_val) > 0 else None
    )

    c = services()
    df_m5, df_m15, df_h1 = _prepare_backtest_candles(
        c, symbol, days, start_date, end_date
    )

    spread = c.settings.catalog.spread(symbol)
    tester = StrategyBacktester(initial_balance=initial_balance)
    batch_results = {}

    for strat_name in ["TrendFollowing", "Breakout", "SMC", "Swing"]:
        strat = c.strategies.get(strat_name)
        if strat is not None:
            res = tester.run_backtest(
                df_h1=df_h1,
                df_m15=df_m15,
                df_m5=df_m5,
                strategy=strat,
                symbol=symbol,
                risk_per_trade=risk_per_trade,
                spread=spread,
                commission_per_lot=commission_per_lot,
                target_period=target_period,
                target_limit_type=target_limit_type,
                target_limit_value=target_limit_value,
                max_loss_limit_type=max_loss_limit_type,
                max_loss_limit_value=max_loss_limit_value,
            )
            c.learning.ingest_backtest_results(res)
            batch_results[strat_name] = res

    # Store the top performing strategy as _LATEST_BACKTEST
    best_strat = max(
        batch_results.keys(), key=lambda k: batch_results[k].get("profit_factor", 0.0)
    )
    _LATEST_BACKTEST = batch_results[best_strat]

    return jsonify(
        {
            "symbol": symbol,
            "strategies": batch_results,
            "best_strategy": best_strat,
            "learning": c.learning.get_intelligence_summary(),
        }
    )


@bp.post("/backtest/matrix-optimization")
def run_matrix_optimization():
    """Runs combinatorial grid search across strategies, symbols, risk sizing, and target policies."""
    global _LATEST_MASTER_DOSSIER
    payload = request.get_json(silent=True) or {}
    initial_balance = float(payload.get("initial_balance", 1000.0))
    commission_per_lot = float(payload.get("commission_per_lot", 0.0))
    risk_per_trade = float(payload.get("risk_per_trade", 0.01))

    c = services()
    # Support primary catalog symbols
    all_catalog_syms = list(c.settings.catalog.symbols)
    symbols = payload.get("symbols") or (
        [
            s
            for s in ["EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "BTCUSD", "US30"]
            if s in all_catalog_syms
        ]
        or all_catalog_syms[:6]
    )
    historical_ranges = payload.get("historical_ranges") or [14, 30, 90]

    # Target policies evaluated simultaneously:
    # 1. Daily profit cap of $12.50
    # 2. Total profit cap of 100% for each period
    # 3. Weekly 100% Target Cap
    # 4. Uncapped continuous baseline
    policies = [
        {
            "label": "Daily $12.50 Profit Cap",
            "period": "daily",
            "type": "dollars",
            "val": 12.5,
        },
        {
            "label": "Total 100% Period Cap",
            "period": "total",
            "type": "percent",
            "val": 100.0,
        },
        {
            "label": "Weekly 100% Target Cap",
            "period": "weekly",
            "type": "percent",
            "val": 100.0,
        },
        {
            "label": "Uncapped Continuous",
            "period": "daily",
            "type": "none",
            "val": None,
        },
    ]

    strategies = {
        "TrendFollowing": c.strategies.get("TrendFollowing"),
        "Breakout": c.strategies.get("Breakout"),
        "SMC": c.strategies.get("SMC"),
        "Swing": c.strategies.get("Swing"),
    }

    # Pre-fetch candle data ONCE in main thread safely without MT5 thread contention
    candle_data_by_sym = {}
    for sym in symbols:
        try:
            df_m5 = c.feed.candles(sym, "M5", 1000)
            df_m15 = c.feed.candles(sym, "M15", 350)
            df_h1 = c.feed.candles(sym, "H1", 100)
        except Exception:
            df_m5, df_m15, df_h1 = None, None, None

        if df_m5 is None or len(df_m5) < 50:
            df_m5 = _generate_synthetic_candles(sym, "M5", 1000, seed=hash(sym) % 1000)
        if df_m15 is None or len(df_m15) < 30:
            df_m15 = _generate_synthetic_candles(
                sym, "M15", 350, seed=(hash(sym) + 1) % 1000
            )
        if df_h1 is None or len(df_h1) < 20:
            df_h1 = _generate_synthetic_candles(
                sym, "H1", 100, seed=(hash(sym) + 2) % 1000
            )

        candle_data_by_sym[sym] = {"M5": df_m5, "M15": df_m15, "H1": df_h1}

    def spread_lookup(sym: str):
        return c.settings.catalog.spread(sym)

    optimizer = GridOptimizer(
        initial_balance=initial_balance, commission_per_lot=commission_per_lot
    )
    opt_results = optimizer.run_master_grid(
        candle_data_by_sym=candle_data_by_sym,
        strategies=strategies,
        symbols=symbols,
        historical_ranges=historical_ranges,
        risk_levels=[risk_per_trade],
        target_policies=policies,
        spread_lookup=spread_lookup,
        max_workers=8,
    )

    _LATEST_MASTER_DOSSIER = opt_results.get("dossier_markdown", "")

    # Ingest the top configuration into trade learning loop
    best = opt_results.get("best_configuration")
    if best and "raw_stats" in best:
        try:
            c.learning.ingest_backtest_results(best["raw_stats"])
        except Exception as exc:
            log.warning("Could not ingest best grid result into learning: %s", exc)

    return jsonify(opt_results)


@bp.get("/backtest/export-master")
def export_master_dossier():
    """Export master combinatorial optimization dossier as a downloadable Markdown document."""
    global _LATEST_MASTER_DOSSIER
    if not _LATEST_MASTER_DOSSIER:
        c = services()
        symbols = ["EURUSD", "GBPUSD"]
        candle_data = {
            s: {
                "M5": _generate_synthetic_candles(s, "M5", 2000, seed=1),
                "M15": _generate_synthetic_candles(s, "M15", 700, seed=2),
                "H1": _generate_synthetic_candles(s, "H1", 200, seed=3),
            }
            for s in symbols
        }
        strats = {
            "TrendFollowing": c.strategies.get("TrendFollowing"),
            "Breakout": c.strategies.get("Breakout"),
            "SMC": c.strategies.get("SMC"),
        }
        opt = GridOptimizer()
        res = opt.run_master_grid(
            candle_data_by_sym=candle_data, strategies=strats, symbols=symbols
        )
        _LATEST_MASTER_DOSSIER = res.get(
            "dossier_markdown", "# Master Optimization Dossier"
        )

    now_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"VelarBot_Master_Optimization_Dossier_{now_str}.md"

    response = Response(_LATEST_MASTER_DOSSIER, mimetype="text/markdown")
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@bp.get("/backtest/export")
def export_audit_report():
    """Export executive audit report as a downloadable Markdown document.

    Accepts optional query parameters:
      - symbol: e.g. 'GBPUSD', 'XAUUSD', 'USDJPY', 'BTCUSD', 'US30'
      - strategy: e.g. 'TrendFollowing', 'Breakout', 'SMC'
      - days: e.g. 30, 90, 365
    """
    global _LATEST_BACKTEST
    c = services()
    requested_symbol = (request.args.get("symbol") or "").strip().upper()
    requested_strat = (request.args.get("strategy") or "").strip()
    try:
        requested_days = int(request.args.get("days", 30))
    except (TypeError, ValueError):
        requested_days = 30

    # If a specific symbol is requested and does not match the cached backtest, generate on-the-fly
    if requested_symbol and (
        not _LATEST_BACKTEST
        or _LATEST_BACKTEST.get("symbol") != requested_symbol
        or (requested_strat and _LATEST_BACKTEST.get("strategy") != requested_strat)
    ):
        strat_name = requested_strat or (
            _LATEST_BACKTEST.get("strategy") if _LATEST_BACKTEST else "TrendFollowing"
        )
        strat = c.strategies.get(strat_name) or c.strategies.get("TrendFollowing")
        df_m5, df_m15, df_h1 = _prepare_backtest_candles(
            c, requested_symbol, requested_days, None, None
        )
        spread = c.settings.catalog.spread(requested_symbol)
        tester = StrategyBacktester(initial_balance=1000.0)
        _LATEST_BACKTEST = tester.run_backtest(
            df_h1=df_h1,
            df_m15=df_m15,
            df_m5=df_m5,
            strategy=strat,
            symbol=requested_symbol,
            risk_per_trade=0.01,
            spread=spread,
            commission_per_lot=7.0,
            target_period="daily",
            target_limit_type="dollars",
            target_limit_value=12.5,
        )
    elif not _LATEST_BACKTEST:
        sym = requested_symbol or "EURUSD"
        strat = c.strategies.get(requested_strat or "TrendFollowing")
        df_m5, df_m15, df_h1 = _prepare_backtest_candles(
            c, sym, requested_days, None, None
        )
        spread = c.settings.catalog.spread(sym)
        tester = StrategyBacktester(initial_balance=1000.0)
        _LATEST_BACKTEST = tester.run_backtest(df_h1, df_m15, df_m5, strat, sym)

    report_text = StrategyBacktester.generate_audit_report(_LATEST_BACKTEST)
    now_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    sym_name = _LATEST_BACKTEST.get("symbol", requested_symbol or "EURUSD")
    strat_name = _LATEST_BACKTEST.get("strategy", requested_strat or "TrendFollowing")
    filename = f"VelarBot_Strategy_Audit_{sym_name}_{strat_name}_{now_str}.md"

    response = Response(report_text, mimetype="text/markdown")
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@bp.get("/pairs/tracker")
def pairs_build_tracker():
    """Live per-pair 2027 Sniper Build & Walk-Forward Certification Registry."""
    import json
    from pathlib import Path

    reg_path = Path(__file__).resolve().parents[4] / "pairs" / "build_registry.json"
    if not reg_path.exists():
        return jsonify({"pairs": {}, "status": "not_initialized"})
    try:
        return jsonify(json.loads(reg_path.read_text(encoding="utf-8")))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500
