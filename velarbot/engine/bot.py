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
from velarbot.risk.risk_manager import RiskManager
from velarbot.runtime.equity import EquityTracker
from velarbot.runtime.pause_flag import PauseFlag
from velarbot.runtime.telemetry import Telemetry
from velarbot.runtime.timing import TimingLog

log = logging.getLogger(__name__)


class TradingBot:
    def __init__(self, client: MT5Client, guard: ConnectionGuard, risk: RiskManager, scanner: Scanner,
                 executor: OrderExecutor, trade_manager: TradeManager, monitor: TradeMonitor,
                 notifier: NotificationHub, reports: ReportBuilder, equity: EquityTracker,
                 pause: PauseFlag, telemetry: Telemetry, timings: TimingLog, settings: RuntimeSettings,
                 app_name: str, app_version: str):
        self.client, self.guard, self.risk, self.scanner = client, guard, risk, scanner
        self.executor, self.trade_manager, self.monitor = executor, trade_manager, monitor
        self.notifier, self.reports, self.equity = notifier, reports, equity
        self.pause, self.telemetry, self.timings, self.cfg = pause, telemetry, timings, settings
        self.app_name, self.app_version = app_name, app_version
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
            self.telemetry.stage("connection", "down", "MT5 initialize failed, retrying")
            time.sleep(5)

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
            self.telemetry.set_value("cycle", self._cycle)
            log.info("Cycle %s", self._cycle)

            with self.telemetry.timed("sync", "sync"):
                self.risk.sync_with_mt5()
            self._poll_closed()
            self._check_drawdown()

            with self.telemetry.timed("manage", "manage") as t:
                actions = self.trade_manager.manage_open_positions()
                t.detail = f"{len(actions)} action(s)"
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
        if self.pause.is_paused():
            self.telemetry.stage("scan", "paused", "new entries paused (/resume)")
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
            log.info("  -> %s %s %s RR=%s", sig.symbol, sig.strategy, sig.direction_label, sig.rr)
            if not self.guard.terminal_ok():
                self.guard.ensure_healthy()
            result = self.executor.send_order(sig)
            if result is None:
                continue
            ticket, volume = result
            if ticket is None:
                continue
            self.telemetry.record_timing("signal_to_fill", (time.time() - t_scan) * 1000, symbol=sig.symbol)
            self.risk.mark_traded(sig.symbol, sig.strategy, sig.time)
            self.notifier.trade_opened(sig.symbol, sig.strategy, sig.direction_label, volume,
                                       sig.entry_price, sig.stop_loss, sig.take_profit, sig.rr)
            placed += 1
        return placed

    # ------------------------------------------------------------ helpers
    def _poll_closed(self) -> None:
        """Detect positions that closed (any way) and notify. Never raises."""
        try:
            for ev in self.monitor.check():
                log.info("  [CLOSED] %s %s | %s | P/L %s", ev.symbol, ev.direction, ev.reason, ev.profit)
                if ev.profit is not None and ev.profit < 0:
                    self.risk.register_loss(ev.symbol)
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
