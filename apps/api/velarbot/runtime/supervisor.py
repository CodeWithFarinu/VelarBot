"""Supervisor: starts/stops the bot process, restarts it on crash or hang."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
from typing import List, Optional

from velarbot.config.settings import Settings
from velarbot.notifications.hub import NotificationHub
from velarbot.runtime.bot_log import BotLog
from velarbot.runtime.pause_flag import PauseFlag
from velarbot.runtime.state_store import StateStore

log = logging.getLogger(__name__)

ACTIONS = ("start", "stop", "restart", "pause", "resume")


class Supervisor:
    def __init__(
        self,
        settings: Settings,
        state: StateStore,
        bot_log: BotLog,
        pause: PauseFlag,
        notifier: NotificationHub,
    ):
        self._s = settings
        self._state, self._bot_log, self._pause, self._notifier = (
            state,
            bot_log,
            pause,
            notifier,
        )
        self.proc: Optional[subprocess.Popen] = None
        self._log_handle = None
        self.want_running = False
        self.started_at: Optional[float] = None
        self.restarts = 0
        self._recent: List[float] = []
        self._lock = threading.RLock()
        threading.Thread(target=self._watch, daemon=True).start()

    # ---- process control
    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def start(self) -> bool:
        with self._lock:
            self.want_running = True
            if self.running():
                return False
            self._bot_log.rotate_if_large()
            self._log_handle = open(
                self._bot_log.file, "a", encoding="utf-8", buffering=1
            )
            env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
            self.proc = subprocess.Popen(
                [sys.executable, "-u", "main.py"],
                cwd=self._s.paths.base_dir,
                stdout=self._log_handle,
                stderr=subprocess.STDOUT,
                env=env,
            )
            self.started_at = time.time()
            return True

    def _kill(self) -> None:
        if self.running():
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(3)
        if self._log_handle:
            self._log_handle.close()
            self._log_handle = None

    def stop(self) -> bool:
        with self._lock:
            self.want_running = False
            was = self.running()
            self._kill()
            return was

    # ---- watchdog
    def _restart(self, why: str) -> None:
        now = time.time()
        self._recent = [t for t in self._recent if now - t < 600] + [now]
        self.restarts += 1
        if len(self._recent) > 5:
            self.want_running = False
            self._notifier.supervisor(
                f"{why}. Crashed {len(self._recent)}x in 10 min - "
                "auto-restart DISABLED. Check /logs then /startbot."
            )
            return
        self._notifier.supervisor(f"{why} - restarting bot.")
        self._kill()
        time.sleep(2)
        self.start()

    def _watch(self) -> None:
        while True:
            time.sleep(5)
            try:
                with self._lock:
                    if not self.want_running:
                        continue
                    if not self.running():
                        self._restart(
                            f"Bot exited (code {self.proc.returncode if self.proc else '?'})"
                        )
                        continue
                    ref = max(
                        self._state.read().get("heartbeat", 0), self.started_at or 0
                    )
                    if time.time() - ref > self._s.runtime.hang_seconds:
                        self._restart(
                            f"Bot unresponsive for {self._s.runtime.hang_seconds}s"
                        )
            except Exception as exc:
                log.error("watchdog error: %s", exc)

    # ---- user actions (dashboard / Telegram / API)
    def do(self, action: str) -> Optional[str]:
        name = self._s.app_name
        if action == "start":
            if self.start():
                self._notifier.announce(
                    f"{name} starting",
                    "Bot start requested. You'll get another alert once MT5 is connected.",
                    "bot-start-req",
                )
                return "Starting bot..."
            return "Already running."
        if action == "stop":
            if self.stop():
                self._notifier.announce(
                    f"{name} stopped",
                    "Bot stopped. Open trades keep their broker SL/TP, but break-even, partials and trailing are not managed.",
                    "bot-stop",
                )
                return (
                    "Bot stopped. Open trades keep their broker SL/TP, but break-even, partials and "
                    "trailing are NOT managed while stopped."
                )
            return "Already stopped."
        if action == "restart":
            self.stop()
            self.start()
            self._notifier.announce(
                f"{name} restarting", "Bot is restarting.", "bot-restart"
            )
            return "Restarting bot..."
        if action == "pause":
            self._pause.pause()
            self._notifier.announce(
                f"{name} paused",
                "No new entries. Open trades are still managed.",
                "bot-pause",
            )
            return "Paused: no new entries. Open trades are still managed."
        if action == "resume":
            self._pause.resume()
            self._notifier.announce(
                f"{name} resumed", "New entries allowed again.", "bot-resume"
            )
            return "Resumed: new entries allowed."
        return None
