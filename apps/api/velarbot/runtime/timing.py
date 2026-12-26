"""Execution timing log (JSON lines) + context manager used to time pipeline stages."""

from __future__ import annotations

import json
import time
from collections import deque
from pathlib import Path
from typing import Any, Dict, Optional

from velarbot.runtime.state_store import StateStore


class TimingLog:
    def __init__(self, path: Path):
        self._path = path

    def record(self, name: str, ms: float, **extra: Any) -> None:
        try:
            with open(self._path, "a", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        {
                            "t": round(time.time(), 1),
                            "name": name,
                            "ms": round(ms, 1),
                            **extra,
                        }
                    )
                    + "\n"
                )
        except OSError:
            pass

    def trim(self, limit: int = 5_000_000) -> None:
        try:
            if self._path.exists() and self._path.stat().st_size > limit:
                self._path.replace(self._path.with_suffix(".old"))
        except OSError:
            pass

    def summary(self, n: int = 3000) -> Dict[str, Any]:
        rows = []
        try:
            with open(self._path, encoding="utf-8") as f:
                for line in deque(f, maxlen=n):
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        pass
        except OSError:
            pass
        by: Dict[str, list] = {}
        for r in rows:
            by.setdefault(r["name"], []).append(r["ms"])
        stats = {}
        for name, values in by.items():
            values.sort()
            stats[name] = {
                "n": len(values),
                "avg": round(sum(values) / len(values)),
                "p95": round(values[int(0.95 * (len(values) - 1))]),
                "max": round(values[-1]),
            }
        orders = [r for r in rows if r["name"] == "order_send"][-8:]
        return {"stats": stats, "orders": orders}


class StageTimer:
    """``with telemetry.timed("scan", "scan") as t: ...; t.detail = "3 signal(s)"``"""

    def __init__(
        self,
        state: StateStore,
        timings: TimingLog,
        name: str,
        stage_name: Optional[str] = None,
    ):
        self._state, self._timings = state, timings
        self.name, self.stage_name = name, stage_name
        self.detail, self.ms = "", 0.0
        self._t0 = 0.0

    def __enter__(self) -> "StageTimer":
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.ms = (time.perf_counter() - self._t0) * 1000
        self._timings.record(self.name, self.ms)
        if self.stage_name:
            self._state.stage(
                self.stage_name,
                "error" if exc_type else "ok",
                str(exc)[:120] if exc_type else self.detail,
                round(self.ms),
            )
        return False
