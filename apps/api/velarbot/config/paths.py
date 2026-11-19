"""Every file the application reads or writes lives here - one place to look."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Paths:
    base_dir: Path
    var_dir: Path

    # shared runtime state (bot process writes, control process reads)
    @property
    def state_file(self) -> Path:
        return self.var_dir / "state.json"

    @property
    def timing_file(self) -> Path:
        return self.var_dir / "timings.jsonl"

    @property
    def equity_file(self) -> Path:
        return self.var_dir / "equity_curve.jsonl"

    @property
    def pause_flag(self) -> Path:
        return self.var_dir / "PAUSE"

    @property
    def bot_log(self) -> Path:
        return self.var_dir / "bot.log"

    @property
    def log_clear_offset(self) -> Path:
        return self.var_dir / "log_clear_offset"

    @property
    def known_positions(self) -> Path:
        return self.var_dir / "known_positions.json"

    # configuration edited from the dashboard
    @property
    def strategy_config(self) -> Path:
        return self.var_dir / "strategy_config.json"

    # web push
    @property
    def push_subscriptions(self) -> Path:
        return self.var_dir / "push_subs.json"

    @property
    def vapid_private(self) -> Path:
        return self.var_dir / "vapid_private.pem"

    @property
    def vapid_public(self) -> Path:
        return self.var_dir / "vapid_public.txt"

    # web assets
    @property
    def web_static(self) -> Path:
        return self.base_dir / "velarbot" / "web" / "static"

    def ensure(self) -> "Paths":
        self.var_dir.mkdir(parents=True, exist_ok=True)
        return self
