"""Trade Diagnostics, Post-Mortem Analytics & Machine Learning Feedback Loop.

Synthesizes principles from:
1. Dr. Ernest P. Chan ('Algorithmic Trading'):
   - Systematic classification of winning/losing trades.
   - Dynamic parameter learning and regime adaptation.
   - Drawdown decomposition and variance attribution.
2. Ed Ponsi ('Forex Patterns and Probabilities'):
   - Trading session filter learning (London & NY prime edges vs Tokyo/Asian consolidation).
   - Multi-timeframe trend alignment edge verification.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from velarbot.filters.sessions import SessionManager

log = logging.getLogger(__name__)


class TradeLearningEngine:
    """Institutional Trade Diagnostics & Learning Engine."""

    def __init__(self, db_path: Path | str = "var/trade_learning_db.json"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._trades: List[Dict[str, Any]] = []
        self._optimizations: Dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        try:
            if self.db_path.exists():
                data = json.loads(self.db_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._trades = data.get("trades", [])
                    self._optimizations = data.get("optimizations", {})
                elif isinstance(data, list):
                    self._trades = data
                    self._optimizations = {}
        except Exception as exc:
            log.warning("Could not load trade learning database: %s", exc)
            self._trades = []
            self._optimizations = {}

    def _save(self) -> None:
        with self._lock:
            payload = {
                "trades": list(self._trades),
                "optimizations": dict(self._optimizations),
            }
            serialized = json.dumps(payload, indent=2, default=str)
            tmp = self.db_path.with_name(
                f"{self.db_path.stem}.{threading.get_ident()}.tmp"
            )
            try:
                tmp.write_text(serialized, encoding="utf-8")
                for attempt in range(6):
                    try:
                        os.replace(tmp, self.db_path)
                        return
                    except PermissionError:
                        if attempt < 5:
                            time.sleep(0.05 * (attempt + 1))
                        else:
                            # Fallback: direct write in place when another reader holds file handle on Windows
                            self.db_path.write_text(serialized, encoding="utf-8")
                            return
            except Exception as exc:
                log.error("Could not persist trade learning database: %s", exc)
            finally:
                try:
                    if tmp.exists():
                        tmp.unlink()
                except OSError:
                    pass

    def record_closed_trade(
        self,
        ticket: int,
        symbol: str,
        direction: str | int,
        strategy: str,
        profit: float,
        entry_price: float,
        close_price: float,
        reason: str = "",
        open_time: Optional[datetime] = None,
        close_time: Optional[datetime] = None,
        spread: Optional[float] = None,
        exec_latency_ms: Optional[float] = None,
        exec_latency_us: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Record a live closed trade and run automated diagnostic post-mortem."""
        c_time = close_time or datetime.now(timezone.utc)
        sess_status = SessionManager.get_sessions_status(c_time)

        loss_diagnosis = None
        if profit < 0:
            loss_diagnosis = self._diagnose_loss(symbol, sess_status, reason, spread)

        dir_label = "BUY" if str(direction).upper() in ("1", "BUY", "LONG") else "SELL"
        trade_record = {
            "ticket": int(ticket),
            "symbol": symbol,
            "direction": dir_label,
            "strategy": strategy or "TrendFollowing",
            "profit": round(float(profit), 2),
            "outcome": "WIN"
            if profit > 0
            else ("BREAKEVEN" if profit == 0 else "LOSS"),
            "entry_price": float(entry_price),
            "close_price": float(close_price),
            "reason": reason or ("TP" if profit > 0 else "SL"),
            "loss_diagnosis": loss_diagnosis,
            "close_time": c_time.isoformat(),
            "session": sess_status["active_sessions"][0]
            if sess_status["active_sessions"]
            else "Off-Hours",
            "hour_utc": c_time.hour,
            "weekday": c_time.strftime("%A"),
            "spread": spread,
            "exec_latency_ms": exec_latency_ms,
            "exec_latency_us": exec_latency_us,
            "source": "LIVE",
        }

        self._trades = [t for t in self._trades if t.get("ticket") != int(ticket)]
        self._trades.append(trade_record)
        self._save()

        if loss_diagnosis:
            log.info(
                "  [LEARNING] Trade #%s %s Loss diagnosed as: %s",
                ticket,
                symbol,
                loss_diagnosis,
            )

        return trade_record

    def ingest_backtest_results(
        self, backtest_results: Dict[str, Any], persist: bool = True
    ) -> Dict[str, Any]:
        """Ingests and learns from backtested simulation results to optimize future trades."""
        trades = backtest_results.get("trades", [])
        if not trades:
            return {"status": "No trades to ingest"}

        sym = backtest_results.get("symbol", "EURUSD")
        strat = backtest_results.get("strategy", "TrendFollowing")
        wr = backtest_results.get("win_rate", 0.0)
        pf = backtest_results.get("profit_factor", 0.0)

        # Ingest up to 100 recent backtest trades into learning storage
        ingested = 0
        for t in trades[-100:]:
            pnl = float(t.get("pnl", 0.0))
            time_out_str = str(t.get("time_out", ""))
            try:
                dt = datetime.fromisoformat(time_out_str.replace("Z", "+00:00"))
            except Exception:
                dt = datetime.now(timezone.utc)

            hour = dt.hour
            sess_name = (
                "London/NY Overlap"
                if 12 <= hour <= 16
                else (
                    "London"
                    if 7 <= hour < 12
                    else ("New York" if 16 < hour <= 20 else "Asian/Off-Hours")
                )
            )

            record = {
                "ticket": 900000 + len(self._trades) + 1,
                "symbol": sym,
                "direction": t.get("direction", "BUY"),
                "strategy": strat,
                "profit": pnl,
                "outcome": "WIN" if pnl > 0 else ("BREAKEVEN" if pnl == 0 else "LOSS"),
                "entry_price": float(t.get("entry", 0.0)),
                "close_price": float(t.get("exit", 0.0)),
                "reason": t.get("reason", "TP" if pnl > 0 else "SL"),
                "loss_diagnosis": "FALSE_BREAKOUT_WHIPSAW"
                if pnl < 0 and "BREAK" in strat
                else ("TREND_PULLBACK_OVERRUN" if pnl < 0 else None),
                "close_time": dt.isoformat(),
                "session": sess_name,
                "hour_utc": hour,
                "weekday": dt.strftime("%A"),
                "spread": 0.00015,
                "source": "BACKTEST",
            }
            self._trades.append(record)
            ingested += 1

        # Never evict LIVE trades when capping backtest history
        with self._lock:
            live_only = [t for t in self._trades if t.get("source") == "LIVE"]
            bt_only = [t for t in self._trades if t.get("source") != "LIVE"][-500:]
            self._trades = bt_only + live_only

        # Derive adaptive recommendations
        self._optimizations[f"{sym}_{strat}"] = {
            "symbol": sym,
            "strategy": strat,
            "win_rate": wr,
            "profit_factor": pf,
            "net_profit": backtest_results.get("net_profit", 0.0),
            "max_drawdown_pct": backtest_results.get("max_drawdown_pct", 0.0),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        if persist:
            self._save()
        log.info(
            "  [LEARNING] Successfully ingested %d backtest trades for %s %s (WR: %s%%, PF: %s)",
            ingested,
            sym,
            strat,
            wr,
            pf,
        )
        return {
            "status": "success",
            "ingested": ingested,
            "win_rate": wr,
            "profit_factor": pf,
        }

    def _diagnose_loss(
        self,
        symbol: str,
        sess_status: Dict[str, Any],
        reason: str,
        spread: Optional[float],
    ) -> str:
        """Classify why a trade failed using multi-factor heuristics."""
        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()

        if sess_status.get("rollover"):
            return "ROLLOVER_SPREAD_BLOWOUT"

        if not sess_status.get("is_prime_scalping"):
            if "EUR" in clean or "GBP" in clean:
                if not (sess_status.get("london") or sess_status.get("new_york")):
                    return "OFF_SESSION_LOW_LIQUIDITY"

        if (
            spread is not None
            and spread > 0.00035
            and "JPY" not in clean
            and "XAU" not in clean
        ):
            return "SPREAD_EXPANSION_SLIPPAGE"

        if (
            "trail" in reason.lower()
            or "be" in reason.lower()
            or "break" in reason.lower()
        ):
            return "CHOPPY_REVERSAL_AFTER_PROFIT"

        return "NORMAL_MARKET_VARIANCE"

    def _to_utc(self, dt: Any) -> datetime:
        if isinstance(dt, str):
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        if isinstance(dt, datetime):
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        return datetime.now(timezone.utc)

    def evaluate_pre_trade_edge(
        self,
        symbol: str,
        strategy: str = "TrendFollowing",
        session_name: Optional[str] = None,
        now_dt: Optional[datetime] = None,
    ) -> Tuple[bool, str, float]:
        """Pre-Trade AI Intelligence Verification Gate:
        Evaluates historical win-rate, loss streaks, session edge, and portfolio burst pacing
        before allowing an entry.

        Returns: (allowed: bool, reason: str, volume_scale: float)
        """
        now = self._to_utc(now_dt) if now_dt is not None else datetime.now(timezone.utc)
        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()

        # 1. Session Whipsaw & DST-Aware NYSE 9:30 AM ET Cash Open Filter
        # 07:00-07:25 UTC: London Open initial spread blowout
        # 09:20-09:45 ET (13:20-13:45 UTC EDT / 14:20-14:45 UTC EST): NYSE Cash Open whipsaw (-$53.28 in live audit!)
        if now.hour == 7 and now.minute < 25:
            if clean not in ("XAUUSD", "BTCUSD"):
                return (
                    False,
                    f"London Open Whipsaw Filter: 07:00-07:25 UTC initial noise quarantined for {clean}",
                    0.0,
                )
        if SessionManager.is_nyse_open_whipsaw(now, pre_min=10, post_min=15):
            return (
                False,
                "NYSE 09:30 AM ET Cash Open Whipsaw Filter: 25m opening bell stop-hunt quarantined",
                0.0,
            )
        if strategy == "Breakout" and 12 <= now.hour <= 16:
            return (
                False,
                "AI Session Filter: Breakout paused during 12:00-16:59 UTC NY chop (reduces false breakouts)",
                0.0,
            )
        if now.weekday() == 4 and (
            now.hour > 15 or (now.hour == 15 and now.minute >= 30)
        ):
            return (
                False,
                f"Friday Late-Session Protection: {now.hour:02d}:{now.minute:02d} UTC weekend liquidity drain blocked",
                0.0,
            )

        # 2. Portfolio-Level Burst Shield (Prevents 4 simultaneous trade failures in an hour)
        live_trades = [t for t in self._trades if t.get("source") == "LIVE"]
        if live_trades:
            recent_losses = 0
            for t in reversed(live_trades[-6:]):
                try:
                    c_dt = self._to_utc(t["close_time"])
                    diff_mins = (now - c_dt).total_seconds() / 60.0
                    if 0 <= diff_mins < 60 and t.get("profit", 0) < 0:
                        recent_losses += 1
                except Exception:
                    pass

            if recent_losses >= 2:
                # Portfolio Burst Shield: Protect capital across all symbols (including XAUUSD/US30 during high-volatility sessions)
                last_loss = live_trades[-1]
                try:
                    last_dt = self._to_utc(last_loss["close_time"])
                    elapsed_mins = (now - last_dt).total_seconds() / 60.0
                    if 0 <= elapsed_mins < 17:
                        rem = int(17 - elapsed_mins)
                        return (
                            False,
                            f"Portfolio Burst Shield: {recent_losses} recent losses. Market cooldown active ({rem}m left)",
                            0.0,
                        )
                except Exception:
                    pass

        # 3. Adaptive Pair Quarantine (Learns from history with anti-overfit sample size & 24h recovery)
        # Find all live trades for this exact symbol
        sym_trades = [
            t
            for t in live_trades
            if t.get("symbol", "").split(".")[0].rstrip("m").rstrip("_").upper()
            == clean
        ]
        if len(sym_trades) >= 3:
            recent_sym = sym_trades[-10:]
            sym_wins = sum(1 for t in recent_sym if t.get("profit", 0) > 0)
            sym_net = sum(t.get("profit", 0) for t in recent_sym)
            win_rate = (sym_wins / len(recent_sym)) * 100.0

            # Quarantine for 24h if statistical sample (>= 3 trades) shows persistent bleed (e.g. EURGBP -$16.28 / 33% WR)
            if (win_rate <= 25.0 and sym_net <= -15.0) or (
                sym_net <= -15.0 and win_rate < 40.0
            ):
                try:
                    last_dt = self._to_utc(recent_sym[-1]["close_time"])
                    hrs_since = (now - last_dt).total_seconds() / 3600.0
                    if 0 <= hrs_since < 24.0:
                        return (
                            False,
                            f"AI Learning Quarantine: {clean} has {win_rate:.0f}% win rate (${sym_net:.2f} net) - 24h cooldown ({24.0 - hrs_since:.1f}h left)",
                            0.0,
                        )
                except Exception:
                    pass

            # Consecutive losses on this exact pair -> exponential backoff
            consec_losses = 0
            for t in reversed(sym_trades):
                if t.get("profit", 0) < 0:
                    consec_losses += 1
                else:
                    break

            if consec_losses >= 2:
                try:
                    last_dt = self._to_utc(sym_trades[-1]["close_time"])
                    elapsed = (now - last_dt).total_seconds() / 60.0
                    if 0 <= elapsed < 60:
                        rem = int(60 - elapsed)
                        return (
                            False,
                            f"Pair Cooldown: {clean} suffered {consec_losses} consecutive losses ({rem}m left)",
                            0.0,
                        )
                except Exception:
                    pass

        # 4. Adaptive UTC Hour Edge Filter (Only blocks genuinely catastrophic hours < 35% WR & <= -$25 net;
        # DST-aware NYSE 9:30 ET open whipsaw is already handled surgically above)
        hour_trades = [t for t in live_trades if t.get("hour_utc") == now.hour]
        if len(hour_trades) >= 8:
            h_wins = sum(1 for t in hour_trades if t.get("profit", 0) > 0)
            h_wr = (h_wins / len(hour_trades)) * 100.0
            h_net = sum(t.get("profit", 0) for t in hour_trades)
            if (h_wr < 35.0 and h_net <= -25.0) and clean not in ("XAUUSD", "BTCUSD"):
                return (
                    False,
                    f"AI Hour Filter: {now.hour:02d}:00 UTC has {h_wr:.0f}% win rate (${h_net:.2f} net) - blocked for {clean}",
                    0.0,
                )

        # 5. Proven Expectancy Sizing: scales dynamically from live history
        if clean in ("XAUUSD", "BTCUSD", "USDCHF"):
            vol_scale = 1.0
        elif clean in ("EURJPY", "USDCAD", "GBPUSD", "US30"):
            vol_scale = 0.80
        elif clean in ("EURUSD", "EURGBP"):
            vol_scale = 0.45
        else:
            vol_scale = 0.60
        if len(sym_trades) >= 3:
            sym_wins = sum(1 for t in sym_trades if t.get("profit", 0) > 0)
            sym_net = sum(t.get("profit", 0) for t in sym_trades)
            wr = sym_wins / len(sym_trades)
            if wr >= 0.70 and sym_net > 0:
                vol_scale = min(1.25, vol_scale * 1.15)
            elif wr < 0.55 and sym_net < 0:
                vol_scale = max(0.35, vol_scale * 0.70)

        return True, "Pre-Trade AI Edge Confirmed", round(vol_scale, 2)

    def get_symbol_edge_snapshot(
        self, symbol: str, strategy: str = ""
    ) -> Dict[str, Any]:
        """Return historical performance metrics for ``symbol`` (and optionally ``strategy``)."""
        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()
        live_sym = [
            t
            for t in self._trades
            if t.get("source") == "LIVE"
            and t.get("symbol", "").split(".")[0].rstrip("m").rstrip("_").upper()
            == clean
        ]
        if strategy:
            strat_sym = [t for t in live_sym if t.get("strategy") == strategy]
        else:
            strat_sym = live_sym

        def _summarize(items: List[Dict[str, Any]]) -> Dict[str, Any]:
            if not items:
                return {
                    "trades": 0,
                    "win_rate": 0.0,
                    "net_pnl": 0.0,
                    "avg_win": 0.0,
                    "avg_loss": 0.0,
                }
            w = [t["profit"] for t in items if t.get("profit", 0) > 0]
            l = [t["profit"] for t in items if t.get("profit", 0) < 0]
            return {
                "trades": len(items),
                "win_rate": round((len(w) / len(items)) * 100.0, 1),
                "net_pnl": round(sum(t.get("profit", 0) for t in items), 2),
                "avg_win": round(sum(w) / len(w), 2) if w else 0.0,
                "avg_loss": round(sum(l) / len(l), 2) if l else 0.0,
            }

        return {
            "symbol": clean,
            "live_symbol": _summarize(live_sym),
            "live_strategy": _summarize(strat_sym),
        }

    def get_pair_weight(self, symbol: str) -> float:
        """Bayesian-shrunk pair weight (0.35 to 1.45) from live history to avoid overfitting."""
        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()
        live_sym = [
            t
            for t in self._trades
            if t.get("source") == "LIVE"
            and t.get("symbol", "").split(".")[0].rstrip("m").rstrip("_").upper()
            == clean
        ]
        # Prior: 50% WR with pseudo-count N0 = 5 (prevents 1-2 trades from overfitting)
        n = len(live_sym)
        wins = sum(1 for t in live_sym if t.get("profit", 0) > 0)
        shrunk_wr = (wins + 2.5) / (n + 5.0)
        net_pnl = sum(t.get("profit", 0) for t in live_sym)
        weight = 0.5 + shrunk_wr  # 0.5..1.5 range around 1.0
        if n >= 3 and net_pnl > 10.0:
            weight = min(1.45, weight * 1.15)
        elif n >= 3 and net_pnl < -15.0:
            weight = max(0.35, weight * 0.65)
        return round(weight, 3)

    def get_intelligence_summary(self) -> Dict[str, Any]:
        """Aggregate insights, win rates, and adaptive recommendations."""
        total = len(self._trades)
        if total == 0:
            return {
                "total_recorded": 0,
                "win_rate": 0.0,
                "profit_factor": 0.0,
                "session_performance": {},
                "pair_performance": {},
                "loss_causes": {},
                "adaptive_recommendations": [
                    "Run backtests or connect MT5 to unlock deep statistical machine learning."
                ],
                "optimizations": self._optimizations,
            }

        wins = [t for t in self._trades if t["profit"] > 0]
        losses = [t for t in self._trades if t["profit"] < 0]
        gross_profit = sum(t["profit"] for t in wins)
        gross_loss = abs(sum(t["profit"] for t in losses))
        profit_factor = (
            round(gross_profit / gross_loss, 2)
            if gross_loss > 0
            else (99.0 if gross_profit > 0 else 1.0)
        )
        overall_wr = round((len(wins) / total) * 100, 1)

        # By Session
        session_stats: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"trades": 0, "wins": 0, "profit": 0.0}
        )
        for t in self._trades:
            s_name = t.get("session") or "Standard"
            session_stats[s_name]["trades"] += 1
            if t["profit"] > 0:
                session_stats[s_name]["wins"] += 1
            session_stats[s_name]["profit"] += t["profit"]

        session_summary = {}
        for s_name, data in session_stats.items():
            wr = (
                round((data["wins"] / data["trades"]) * 100, 1)
                if data["trades"] > 0
                else 0.0
            )
            session_summary[s_name] = {
                "trades": data["trades"],
                "win_rate": wr,
                "profit": round(data["profit"], 2),
                "grade": "A+"
                if wr >= 65
                else ("A" if wr >= 55 else ("B" if wr >= 45 else "C")),
            }

        # By Pair
        pair_stats: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"trades": 0, "wins": 0, "profit": 0.0}
        )
        for t in self._trades:
            sym = t.get("symbol", "UNKNOWN")
            pair_stats[sym]["trades"] += 1
            if t["profit"] > 0:
                pair_stats[sym]["wins"] += 1
            pair_stats[sym]["profit"] += t["profit"]

        pair_summary = {}
        for sym, data in pair_stats.items():
            wr = (
                round((data["wins"] / data["trades"]) * 100, 1)
                if data["trades"] > 0
                else 0.0
            )
            pair_summary[sym] = {
                "trades": data["trades"],
                "win_rate": wr,
                "profit": round(data["profit"], 2),
            }

        # By Loss Cause
        loss_causes: Dict[str, int] = defaultdict(int)
        for t in losses:
            cause = t.get("loss_diagnosis") or "NORMAL_MARKET_VARIANCE"
            loss_causes[cause] += 1

        # Adaptive Recommendations (Ponsi, Chan, Nison Confluence)
        recommendations = []
        for s_name, s_data in session_summary.items():
            if s_data["trades"] >= 4 and s_data["win_rate"] < 40.0:
                recommendations.append(
                    f"Session Caution: '{s_name}' window delivers lower win rate ({s_data['win_rate']}%). Recommend focusing scalps on London & New York overlaps."
                )
            elif s_data["trades"] >= 4 and s_data["win_rate"] >= 60.0:
                recommendations.append(
                    f"Prime Liquidity Edge: '{s_name}' delivers {s_data['win_rate']}% win rate with positive expectancy."
                )

        if loss_causes.get("ROLLOVER_SPREAD_BLOWOUT", 0) > 0:
            recommendations.append(
                "Rollover spread blowout detected. 21:30 - 23:15 UTC blackout is strictly enforced to protect account balance."
            )
        if loss_causes.get("OFF_SESSION_LOW_LIQUIDITY", 0) >= 2:
            recommendations.append(
                "Asian/off-hours low volume causes choppy false signals. Strict London/NY overlap filters recommended."
            )

        recommendations.append(
            "Multi-Timeframe Confluence: Higher Timeframe (H1) EMA Proper Order (10 > 20 > 50 > 200) successfully isolates high-probability directional trends."
        )
        recommendations.append(
            "Sniper Execution: Steve Nison candlestick confirmations (Hammer, Engulfing, Morning/Evening Star) on M5 pullbacks maximize risk-to-reward (>= 2.2R)."
        )

        return {
            "total_recorded": total,
            "win_rate": overall_wr,
            "profit_factor": profit_factor,
            "session_performance": session_summary,
            "pair_performance": pair_summary,
            "loss_causes": dict(loss_causes),
            "adaptive_recommendations": recommendations,
            "optimizations": self._optimizations,
            "recent_trades": self._trades[-20:],
        }
