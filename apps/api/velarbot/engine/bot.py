"""The trading bot's self-healing main loop.

* waits for internet + MT5 broker link before every cycle and resumes the instant both are back
* publishes heartbeat / stage status / timings for the dashboard, Telegram and the watchdog
* honours pause (no new entries; trade management keeps running)
* reports are scheduled by hour/date keys, so an outage cannot make them skip
* every closed position (SL / TP / manual / dashboard / bot) triggers Telegram + push
"""

from __future__ import annotations

import logging
import time
from datetime import date, datetime
from typing import List, Optional

from velarbot.broker.connection_guard import ConnectionGuard
from velarbot.broker.executor import OrderExecutor
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.settings import RuntimeSettings
from velarbot.domain.models import Signal
from velarbot.engine.scanner import Scanner
from velarbot.engine.trade_manager import TradeManager
from velarbot.engine.trade_monitor import TradeMonitor
from velarbot.notifications.hub import NotificationHub
from velarbot.notifications.reports import ReportBuilder
from velarbot.patterns.service import PatternService
from velarbot.risk.risk_manager import RiskManager
from velarbot.runtime.equity import EquityTracker
from velarbot.runtime.pause_flag import PauseFlag
from velarbot.runtime.telemetry import Telemetry
from velarbot.runtime.timing import TimingLog

log = logging.getLogger(__name__)


class TradingBot:
    def __init__(
        self,
        client: MT5Client,
        guard: ConnectionGuard,
        risk: RiskManager,
        scanner: Scanner,
        executor: OrderExecutor,
        trade_manager: TradeManager,
        monitor: TradeMonitor,
        notifier: NotificationHub,
        reports: ReportBuilder,
        equity: EquityTracker,
        pause: PauseFlag,
        telemetry: Telemetry,
        timings: TimingLog,
        settings: RuntimeSettings,
        app_name: str,
        app_version: str,
        pattern_service: PatternService | None = None,
        learning=None,
        time_machine=None,
        news_sentinel=None,
        gemini_monitor=None,
        background_optimizer=None,
    ):
        self.client, self.guard, self.risk, self.scanner = client, guard, risk, scanner
        self.executor, self.trade_manager, self.monitor = (
            executor,
            trade_manager,
            monitor,
        )
        self.notifier, self.reports, self.equity = notifier, reports, equity
        self.pause, self.telemetry, self.timings, self.cfg = (
            pause,
            telemetry,
            timings,
            settings,
        )
        self.app_name, self.app_version = app_name, app_version
        self.pattern_service = pattern_service
        self.learning = learning
        self.time_machine = time_machine
        self.news_sentinel = news_sentinel
        self.gemini_monitor = gemini_monitor
        self.background_optimizer = background_optimizer
        self._cycle = 0
        self._last_hour_key: Optional[str] = None
        self._last_daily: Optional[date] = None

    # ------------------------------------------------------------ lifecycle
    def run(self) -> None:
        log.info("=" * 60)
        log.info("%s v%s - SELF-HEALING", self.app_name, self.app_version)
        log.info("=" * 60)
        self.timings.trim()

        while not self.client.connect():
            self.telemetry.stage(
                "connection", "down", "MT5 initialize failed, retrying"
            )
            time.sleep(5)

        # P0.1: day-start equity only after live MT5 connection + dynamic broker server UTC offset verification
        try:
            detected_offset = self.client.detect_broker_utc_offset(
                default=getattr(self.scanner, "_broker_utc_offset_hours", 2.0)
            )
            if hasattr(self.scanner, "_broker_utc_offset_hours"):
                self.scanner._broker_utc_offset_hours = detected_offset
            log.info("Verified Broker Server UTC Offset: UTC%+.1f", detected_offset)
        except Exception:
            pass

        while not self.risk.init_after_connect():
            log.error("Waiting for live MT5 equity before risk init...")
            time.sleep(5)

        if self.pattern_service is not None:
            self.pattern_service.start()
        if self.background_optimizer is not None:
            self.background_optimizer.start()

        self.notifier.bot_started()
        self.telemetry.stage("connection", "ok", "connected")
        self._poll_closed()
        log.info("Bot started. Press Ctrl+C to stop.")

        try:
            while True:
                t_cycle = time.time()
                if not self._run_cycle():
                    continue
                self.telemetry.record_timing("cycle", (time.time() - t_cycle) * 1000)
                self._wait_next_cycle(t_cycle)
        except KeyboardInterrupt:
            log.info("Bot stopped")
        finally:
            if self.pattern_service is not None:
                self.pattern_service.stop()
            if self.background_optimizer is not None:
                self.background_optimizer.stop()
            self.client.shutdown()

    def _wait_next_cycle(self, t_cycle: float) -> None:
        last_poll = time.time()
        while time.time() - t_cycle < self.cfg.scan_interval_sec:
            time.sleep(1)
            if time.time() - last_poll >= self.cfg.close_poll_sec:
                self._poll_closed()
                last_poll = time.time()

    # ------------------------------------------------------------ one cycle
    def _run_cycle(self) -> bool:
        """Returns False if the cycle failed (caller restarts it immediately)."""
        try:
            down = self.guard.ensure_healthy()
            if down > 5:
                self.notifier.connection_restored(down)

            now = datetime.now()
            if not getattr(self.risk, "_ready", True):
                self.risk.init_after_connect()
            self.telemetry.set_value("cycle", self._cycle)
            log.info("Cycle %s", self._cycle)

            with self.telemetry.timed("sync", "sync"):
                self.risk.sync_with_mt5()
                if self.risk.check_and_lock_daily():
                    self.telemetry.stage("risk", "locked", "daily loss limit")
                    log.warning("[RISK] Daily lock active — no new entries")
            self._poll_closed()
            self._check_drawdown()

            with self.telemetry.timed("manage", "manage") as t:
                actions = self.trade_manager.manage_open_positions()
                t.detail = f"{len(actions)} action(s)"
                self.telemetry.set_value(
                    "reversal_alerts",
                    getattr(self.trade_manager, "reversal_alerts", {}),
                )
            for action in actions:
                log.info("  [TM] %s", action)

            self._scan_and_execute()
            log.info("  Open positions: %s", self.risk.get_open_count())

            with self.telemetry.timed("logs", "logs"):
                self._cycle += 1
                self._scheduled_reports(now)
            return True
        except Exception as exc:
            log.error("Cycle error: %s", exc)
            self.telemetry.stage("scan", "error", str(exc)[:120])
            time.sleep(5)
            return False

    def _scan_and_execute(self) -> None:
        if (
            self.pause.is_paused()
            or getattr(self.risk, "daily_locked", False)
            or not getattr(self.risk, "_ready", True)
        ):
            self.telemetry.stage("scan", "paused", "new entries paused or risk locked")
            self.telemetry.stage("execute", "paused", "")
            return
        t_scan = time.time()
        with self.telemetry.timed("scan", "scan") as t:
            signals = self.scanner.scan(use_latest_only=True, live=True)
            t.detail = f"{len(signals)} signal(s)"
        with self.telemetry.timed("execute", "execute") as t:
            placed = self._execute_signals(signals, t_scan) if signals else 0
            t.detail = f"{placed} order(s)"

    def _execute_signals(self, signals: List[Signal], t_scan: float) -> int:
        placed = 0
        for sig in signals:
            log.info(
                "  -> %s %s %s RR=%s",
                sig.symbol,
                sig.strategy,
                sig.direction_label,
                sig.rr,
            )
            # Drift guard
            try:
                broker = self.client  # type: ignore
                from velarbot.config.settings import get_settings

                cat = get_settings().catalog
                tick = self.client.tick(cat.to_broker(sig.symbol))
                drift_r = getattr(self.risk._cfg, "entry_drift_r", 0.25)
                if tick is not None:
                    px = tick.ask if sig.direction == 1 else tick.bid
                    risk = abs(sig.entry_price - sig.stop_loss)
                    if risk > 0 and abs(px - sig.entry_price) > drift_r * risk:
                        log.info("  skip %s: price drift > %.2fR", sig.symbol, drift_r)
                        continue
            except Exception:
                pass
            ok, reason = self.risk.can_open_trade(
                sig.symbol,
                sig.direction,
                sig.strategy,
                entry=sig.entry_price,
                stop_loss=sig.stop_loss,
            )
            if not ok:
                log.info("  skip %s: re-check (%s)", sig.symbol, reason)
                continue

            # ---------------------------------------------------------
            # Macro News Sentinel (day-trader-skill News Guard)
            # ---------------------------------------------------------
            if self.news_sentinel is not None:
                try:
                    news_risk = self.news_sentinel.assess_symbol_risk(sig.symbol)
                    if news_risk.get("emergency_halt"):
                        hl = news_risk.get("headlines", [{}])[0].get(
                            "title", "High volatility macro news"
                        )
                        log.warning(
                            "  skip %s: Blocked by News Sentinel Emergency Halt (%s)",
                            sig.symbol,
                            hl,
                        )
                        continue
                    elif news_risk.get("has_breaking_news"):
                        hl = news_risk.get("headlines", [{}])[0].get("title", "")
                        log.info(
                            "  [NEWS SENTINEL] Active macro context for %s: %s",
                            sig.symbol,
                            hl[:75],
                        )
                except Exception as ns_err:
                    log.debug("News Sentinel evaluation note: %s", ns_err)

            # ---------------------------------------------------------
            # Time Machine Pre-Execution Simulation (10,000 Replays)
            # ---------------------------------------------------------
            if self.time_machine is not None:
                try:
                    feed = getattr(
                        self.scanner, "feed", getattr(self.scanner, "_feed", None)
                    )
                    df_m5_full = (
                        feed.candles(sig.symbol, "M5", 400)
                        if feed is not None
                        else None
                    )
                    df_m5 = df_m5_full.tail(80) if df_m5_full is not None else None
                    if df_m5 is not None and len(df_m5) >= 25:
                        tm_ok, tm_diag = self.time_machine.validate_signal(
                            symbol=sig.symbol,
                            entry=sig.entry_price,
                            stop_loss=sig.stop_loss,
                            take_profit=sig.take_profit,
                            direction=sig.direction,
                            candles_df=df_m5,
                            spread=sig.spread,
                        )
                        if not tm_ok:
                            log.info(
                                "  skip %s: %s",
                                sig.symbol,
                                tm_diag.get("reason", "Time Machine Rejected"),
                            )
                            continue
                        else:
                            log.info(
                                "  [TIME MACHINE] Validated %s: %s",
                                sig.symbol,
                                tm_diag.get("reason"),
                            )
                except Exception as tm_err:
                    log.debug("Time Machine simulation note: %s", tm_err)

            # ---------------------------------------------------------
            # Gemini AI Intelligence Pre-Trade Confirmation Gate
            # ---------------------------------------------------------
            if self.gemini_monitor is not None and self.gemini_monitor.is_active:
                try:
                    headlines = (
                        self.news_sentinel.fetch_market_headlines()
                        if self.news_sentinel is not None
                        else []
                    )
                    news_filter = getattr(self.scanner, "_news", None)
                    cal_events = (
                        news_filter.upcoming_events(sig.symbol)
                        if hasattr(news_filter, "upcoming_events")
                        else []
                    )
                    edge_snap = (
                        self.learning.get_symbol_edge_snapshot(sig.symbol, sig.strategy)
                        if self.learning is not None
                        else {}
                    )
                    feed = getattr(
                        self.scanner, "feed", getattr(self.scanner, "_feed", None)
                    )
                    atr_val = feed.latest_atr(sig.symbol) if feed is not None else None
                    verdict = self.gemini_monitor.evaluate_pre_trade(
                        symbol=sig.symbol,
                        strategy=sig.strategy,
                        direction_label=sig.direction_label,
                        entry=sig.entry_price,
                        stop_loss=sig.stop_loss,
                        take_profit=sig.take_profit,
                        rr=sig.rr,
                        market_snapshot={
                            "atr": atr_val,
                            "rr": sig.rr,
                            "fund_strength": sig.fund_strength,
                        },
                        headlines=headlines,
                        calendar_events=cal_events,
                        edge_snapshot=edge_snap,
                    )
                    if (
                        not verdict.get("approve", True)
                        and verdict.get("confidence", 0) >= 65
                    ):
                        log.info(
                            "  skip %s: [GEMINI GATE] Rejected (%s%%) - %s",
                            sig.symbol,
                            verdict.get("confidence"),
                            verdict.get("reason"),
                        )
                        continue
                    elif verdict.get("source") == "gemini":
                        log.info(
                            "  [GEMINI GATE] Approved %s %s (%s%%): %s",
                            sig.symbol,
                            sig.direction_label,
                            verdict.get("confidence"),
                            verdict.get("reason"),
                        )
                except Exception as gm_err:
                    log.debug("Gemini pre-trade check skipped: %s", gm_err)

            if not self.guard.terminal_ok():
                self.guard.ensure_healthy()
            result = self.executor.send_order(sig)
            if result is None:
                continue
            ticket, volume = result
            if ticket is None:
                continue
            self.telemetry.record_timing(
                "signal_to_fill", (time.time() - t_scan) * 1000, symbol=sig.symbol
            )
            self.risk.mark_traded(sig.symbol, sig.strategy, sig.time)
            self.risk.sync_with_mt5()
            self.notifier.trade_opened(
                sig.symbol,
                sig.strategy,
                sig.direction_label,
                volume,
                sig.entry_price,
                sig.stop_loss,
                sig.take_profit,
                sig.rr,
            )
            placed += 1
        return placed

    # ------------------------------------------------------------ helpers
    def _poll_closed(self) -> None:
        """Detect positions that closed (any way) and notify. Never raises."""
        try:
            for ev in self.monitor.check():
                log.info(
                    "  [CLOSED] %s %s | %s | P/L %s",
                    ev.symbol,
                    ev.direction,
                    ev.reason,
                    ev.profit,
                )
                if ev.profit is not None:
                    self.risk.update_daily_pnl(float(ev.profit))
                    if ev.profit < 0:
                        self.risk.register_loss(ev.symbol, float(ev.profit))
                    elif ev.profit > 0:
                        self.risk.register_win(ev.symbol, float(ev.profit))
                if (
                    getattr(self, "learning", None) is not None
                    and ev.profit is not None
                ):
                    try:
                        self.learning.record_closed_trade(
                            ticket=getattr(ev, "ticket", 0),
                            symbol=ev.symbol,
                            direction=getattr(ev, "direction", "BUY"),
                            strategy=getattr(ev, "strategy", "") or "TrendFollowing",
                            profit=float(ev.profit),
                            entry_price=float(getattr(ev, "entry", 0.0) or 0.0),
                            close_price=float(getattr(ev, "exit_price", 0.0) or 0.0),
                            reason=str(getattr(ev, "reason", "")),
                            spread=getattr(ev, "spread", None),
                            exec_latency_ms=getattr(ev, "exec_latency_ms", None),
                            exec_latency_us=getattr(ev, "exec_latency_us", None),
                        )
                    except Exception as err:
                        log.debug("Learning engine record skipped: %s", err)
                self.notifier.trade_closed(ev)
        except Exception as exc:
            log.error("close monitor error: %s", exc)

    def _check_drawdown(self) -> None:
        if self.equity.record() and not self.pause.is_paused():
            self.pause.pause()
            self.notifier.drawdown_limit_hit(self.equity.limit_pct)
            log.warning("[RISK] Drawdown limit breached - auto-paused")

    def _scheduled_reports(self, now: datetime) -> None:
        hour_key = now.strftime("%Y%m%d%H")
        if now.minute < 5 and hour_key != self._last_hour_key:
            self.notifier.report(self.reports.snapshot())
            self._last_hour_key = hour_key
        if now.hour >= self.cfg.daily_report_hour and self._last_daily != now.date():
            self.notifier.report(self.reports.daily_summary())
            self._last_daily = now.date()
