"""Facade the trading engine uses to publish status + timings (one object to inject)."""

from __future__ import annotations

from typing import Any

from velarbot.runtime.state_store import StateStore
from velarbot.runtime.timing import StageTimer, TimingLog


class Telemetry:
    def __init__(self, state: StateStore, timings: TimingLog):
        self.state = state
        self.timings = timings

    def stage(self, name: str, state: str = "ok", detail: str = "", ms=None) -> None:
        self.state.stage(name, state, detail, ms)

    def set_value(self, key: str, value: Any) -> None:
        self.state.set_value(key, value)

    def record_timing(self, name: str, ms: float, **extra: Any) -> None:
        self.timings.record(name, ms, **extra)

    def timed(self, name: str, stage_name: str | None = None) -> StageTimer:
        return StageTimer(self.state, self.timings, name, stage_name)
