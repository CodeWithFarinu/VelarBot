"""Continuous Background Backtest & Self-Optimization Worker.

Runs non-blocking in a daemon thread alongside the live trading loop:
- Periodically evaluates top pairs and strategies against recent MT5 bars
- Updates Bayesian pair weights and session win-rate rankings in TradeLearningEngine
- Invokes GeminiMonitor.run_autonomous_review() when Gemini is configured
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Optional

from velarbot.analytics.backtester import StrategyBacktester

log = logging.getLogger(__name__)


class BackgroundOptimizer:
    """Non-blocking daemon thread for continuous learning & pair/session optimization."""

    def __init__(
        self,
        feed: Any,
        catalog: Any,
        strategies: Any,
        learning: Any,
        gemini_monitor: Optional[Any] = None,
        interval_sec: int = 1800,
    ):
        self._feed = feed
        self._catalog = catalog
        self._strategies = strategies
        self._learning = learning
        self._gemini = gemini_monitor
        self._interval = max(300, interval_sec)
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, name="BackgroundOptimizer", daemon=True
        )
        self._thread.start()
        log.info("BackgroundOptimizer started (interval=%ss)", self._interval)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def run_once(self) -> dict:
        """Execute one optimization pass across active symbols and strategies."""
        bt = StrategyBacktester(initial_balance=1000.0)
        pair_scores = {}
        for sym in getattr(self._catalog, "symbols", []):
            if self._stop.is_set():
                break
            try:
                df_h1 = self._feed.candles(sym, "H1", 200)
                df_m15 = self._feed.candles(sym, "M15", 300)
                df_m5 = self._feed.candles(sym, "M5", 500)
                if len(df_m5) < 60 or len(df_m15) < 50 or len(df_h1) < 30:
                    continue
                spread = self._catalog.spread(sym, default=0.00015)
                best_pf = 0.0
                for name, strat in self._strategies.items():
                    res = bt.run_backtest(
                        df_h1=df_h1,
                        df_m15=df_m15,
                        df_m5=df_m5,
                        strategy=strat,
                        symbol=sym,
                        spread=spread,
                        target_limit_value=None,
                        max_loss_limit_value=None,
                    )
                    if res.get("total_trades", 0) >= 3:
                        self._learning.ingest_backtest_results(res, persist=False)
                        best_pf = max(best_pf, float(res.get("profit_factor", 0.0)))
                pair_scores[sym] = {
                    "best_pf": round(best_pf, 2),
                    "bayesian_weight": self._learning.get_pair_weight(sym),
                }
            except Exception as exc:
                log.debug("BackgroundOptimizer skip %s: %s", sym, exc)

        if hasattr(self._learning, "_save"):
            self._learning._save()

        if self._gemini is not None and getattr(self._gemini, "is_active", False):
            try:
                summary = self._learning.get_intelligence_summary()
                review = self._gemini.run_autonomous_review(
                    summary, summary.get("recent_trades", [])
                )
                if review:
                    log.info(
                        "[GEMINI SELF-OPTIMIZER] %s", review.get("key_insight", review)
                    )
            except Exception as exc:
                log.debug("Gemini autonomous review skipped: %s", exc)

        return pair_scores

    def _loop(self) -> None:
        # Initial brief delay so startup connection settles
        if self._stop.wait(45):
            return
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception as exc:
                log.debug("BackgroundOptimizer pass error: %s", exc)
            if self._stop.wait(self._interval):
                break
