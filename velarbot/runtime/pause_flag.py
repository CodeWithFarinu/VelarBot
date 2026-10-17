"""File-based pause switch shared by the bot, the dashboard and Telegram."""

from __future__ import annotations

from pathlib import Path


class PauseFlag:
    def __init__(self, path: Path):
        self._path = path

    def is_paused(self) -> bool:
        return self._path.exists()

    def pause(self) -> None:
        self._path.touch()

    def resume(self) -> None:
        self._path.unlink(missing_ok=True)
