from __future__ import annotations

import importlib
import inspect
import logging
import pkgutil
from typing import Dict, Iterator, Tuple

import velarbot.patterns.detectors as detectors_pkg

from .base import BasePattern, PatternContext

log = logging.getLogger(__name__)


class PatternRegistry:
    """Pattern equivalent of StrategyRegistry: drop a BasePattern subclass into detectors/."""

    def __init__(self, context: PatternContext):
        self._context = context
        self._instances: Dict[str, BasePattern] = {}
        self._discover()

    def _discover(self) -> None:
        for mod_info in pkgutil.iter_modules(detectors_pkg.__path__):
            try:
                module = importlib.import_module(
                    f"{detectors_pkg.__name__}.{mod_info.name}"
                )
            except Exception as exc:
                log.error("Pattern discover error (%s): %s", mod_info.name, exc)
                continue
            for _, cls in inspect.getmembers(module, inspect.isclass):
                if (
                    issubclass(cls, BasePattern)
                    and cls is not BasePattern
                    and not inspect.isabstract(cls)
                    and cls.__module__ == module.__name__
                ):
                    instance = cls(self._context)
                    self._instances[instance.name] = instance

    def names(self) -> list[str]:
        return list(self._instances)

    def get(self, name: str) -> BasePattern:
        try:
            return self._instances[name]
        except KeyError:
            raise KeyError(f"Unknown pattern: {name}") from None

    def items(self) -> Iterator[Tuple[str, BasePattern]]:
        return iter(self._instances.items())

    def __len__(self) -> int:
        return len(self._instances)
