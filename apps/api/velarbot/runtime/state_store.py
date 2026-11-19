"""Shared status file. The bot WRITES (heartbeat, stage status); control/dashboard/Telegram READ."""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict


class StateStore:
    def __init__(self, state_file: Path):
        self._file = state_file
        self._lock = threading.Lock()
        self._state: Dict[str, Any] = {"stages": {}}

    # ---- writers (bot process)
    def _flush(self) -> None:
        self._state["heartbeat"] = time.time()
        tmp = self._file.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self._state), encoding="utf-8")
            os.replace(tmp, self._file)
        except OSError:
            pass

    def stage(self, name: str, state: str = "ok", detail: str = "", ms=None) -> None:
        with self._lock:
            self._state["stages"][name] = {
                "status": state,
                "detail": detail,
                "ms": ms,
                "at": datetime.now().strftime("%H:%M:%S"),
            }
            self._flush()

    def set_value(self, key: str, value: Any) -> None:
        with self._lock:
            self._state[key] = value
            self._flush()

    # ---- readers (control process)
    def read(self) -> Dict[str, Any]:
        try:
            return json.loads(self._file.read_text(encoding="utf-8"))
        except Exception:
            return {}
