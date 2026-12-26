"""Persistent strategy enable/disable config (edited from the dashboard / API)."""

from __future__ import annotations

import json
import os
import threading
from copy import deepcopy
from pathlib import Path
from typing import Dict, Optional


class StrategyConfigStore:
    """Reads/writes ``strategy_config.json``. The file is re-read only when it changes on disk
    (the dashboard process writes it, the bot process reads it)."""

    def __init__(self, path: Path, defaults: Dict):
        self._path = path
        self._defaults = defaults
        self._lock = threading.Lock()
        self._mtime: Optional[float] = None
        self._cached: Dict = deepcopy(defaults)

    def load(self) -> Dict:
        with self._lock:
            try:
                mtime = self._path.stat().st_mtime
            except OSError:
                self._mtime, self._cached = None, deepcopy(self._defaults)
                return deepcopy(self._cached)
            if mtime != self._mtime:
                self._cached = self._read()
                self._mtime = mtime
            return deepcopy(self._cached)

    def _read(self) -> Dict:
        cfg = deepcopy(self._defaults)
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except Exception:
            return cfg
        cfg["global_enabled"].update(data.get("global_enabled", {}))
        cfg["per_symbol"] = data.get("per_symbol", {})
        cfg["fundamental_weight"] = data.get(
            "fundamental_weight", cfg["fundamental_weight"]
        )
        cfg["min_regime_score"] = data.get("min_regime_score", cfg["min_regime_score"])
        return cfg

    def save(self, cfg: Dict) -> None:
        with self._lock:
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
            os.replace(tmp, self._path)
            self._mtime = None  # force re-read next time

    def update(self, patch: Dict) -> Dict:
        """Apply a partial update coming from the dashboard/API and persist it."""
        cfg = self.load()
        if "global_enabled" in patch:
            cfg["global_enabled"].update(patch["global_enabled"])
        if "per_symbol" in patch:
            cfg["per_symbol"] = patch["per_symbol"]
        if "fundamental_weight" in patch:
            cfg["fundamental_weight"] = float(patch["fundamental_weight"])
        if "min_regime_score" in patch:
            cfg["min_regime_score"] = float(patch["min_regime_score"])
        self.save(cfg)
        return cfg

    @staticmethod
    def is_enabled(cfg: Dict, strategy: str, symbol: str) -> bool:
        per = cfg.get("per_symbol", {}).get(symbol, {})
        if strategy in per:
            return bool(per[strategy])
        return bool(cfg.get("global_enabled", {}).get(strategy, True))
