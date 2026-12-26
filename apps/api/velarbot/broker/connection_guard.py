"""Connection guard - detects ALL three failure modes and resumes the moment things are back.

1. Internet down              -> socket probe fails
2. MT5 terminal <-> broker    -> terminal_info().connected is False (IPC can still be alive!)
3. Python <-> MT5 terminal    -> terminal_info() is None -> re-initialize
"""

from __future__ import annotations

import logging
import socket
import time

from velarbot.broker.mt5_client import MT5Client
from velarbot.runtime.telemetry import Telemetry

log = logging.getLogger(__name__)


class ConnectionGuard:
    def __init__(self, client: MT5Client, telemetry: Telemetry):
        self._client = client
        self._telemetry = telemetry

    @staticmethod
    def internet_ok(timeout: float = 2.0) -> bool:
        for addr in (("1.1.1.1", 443), ("8.8.8.8", 53)):
            try:
                socket.create_connection(addr, timeout=timeout).close()
                return True
            except OSError:
                pass
        return False

    def terminal_ok(self) -> bool:
        return self._client.broker_connected()

    def ensure_healthy(self) -> float:
        """Return 0.0 when healthy; otherwise block (polling every 1-3 s) until internet and
        broker link are back, and return how many seconds it waited."""
        if self.terminal_ok() and self.internet_ok():
            self._telemetry.stage("connection", "ok", "internet + broker link up")
            return 0.0

        t0 = time.time()
        t_ipc, t_broker = 0.0, t0
        log.warning("[CONN] problem detected - waiting to resume...")
        while True:
            waited = time.time() - t0
            if not self.internet_ok():
                reason = "internet down"
            elif self._client.terminal_info() is None:
                reason = "MT5 IPC lost - reinitializing"
                if time.time() - t_ipc > 3:
                    self._client.reinitialize()
                    t_ipc = time.time()
            elif not self.terminal_ok():
                reason = "MT5 not connected to broker"
                if (
                    time.time() - t_broker > 20
                ):  # usually self-heals; nudge if it doesn't
                    self._client.reinitialize()
                    t_broker = time.time()
            else:
                self._telemetry.stage(
                    "connection", "ok", f"restored after {waited:.0f}s"
                )
                log.info("[CONN] restored after %.0fs - resuming now", waited)
                return waited
            self._telemetry.stage("connection", "down", f"{reason} ({waited:.0f}s)")
            time.sleep(1 if waited < 30 else 3)
