"""Bot log file: tail with a "cleared" offset, rotate when large."""

from __future__ import annotations

from pathlib import Path
from typing import List


class BotLog:
    def __init__(
        self, log_file: Path, offset_file: Path, rotate_bytes: int = 5_000_000
    ):
        self.file = log_file
        self._offset_file = offset_file
        self._rotate_bytes = rotate_bytes

    def _offset(self) -> int:
        try:
            return int(self._offset_file.read_text().strip())
        except Exception:
            return 0

    def clear(self) -> None:
        try:
            self._offset_file.write_text(
                str(self.file.stat().st_size if self.file.exists() else 0)
            )
        except OSError:
            pass

    def rotate_if_large(self) -> None:
        if self.file.exists() and self.file.stat().st_size > self._rotate_bytes:
            self.file.replace(self.file.with_suffix(".old"))

    def tail(self, n: int = 100, query: str = "") -> List[str]:
        """At most the last ``n`` lines (default 100), optionally filtered by ``query``."""
        if not self.file.exists():
            return []
        with open(self.file, "rb") as f:
            offset = self._offset()
            if offset > self.file.stat().st_size:
                offset = 0
            f.seek(offset)
            lines = f.read().decode("utf-8", errors="replace").splitlines()
        if query:
            q = query.lower()
            lines = [ln for ln in lines if q in ln.lower()]
        return lines[-n:]
