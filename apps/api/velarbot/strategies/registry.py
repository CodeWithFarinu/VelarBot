"""Strategy registry - any ``BaseStrategy`` subclass dropped into this package is auto-discovered,
instantiated ONCE, and appears on the dashboard automatically."""

from __future__ import annotations

import importlib
import inspect
import logging
import pkgutil
from typing import Dict, Iterator, List, Tuple

import velarbot.strategies as strategies_pkg
from velarbot.strategies.base import BaseStrategy, StrategyContext

log = logging.getLogger(__name__)


class StrategyRegistry:
    def __init__(self, context: StrategyContext):
        self._context = context
        self._instances: Dict[str, BaseStrategy] = {}
        self._discover()

    def _discover(self) -> None:
        for mod_info in pkgutil.iter_modules(strategies_pkg.__path__):
            try:
                module = importlib.import_module(
                    f"{strategies_pkg.__name__}.{mod_info.name}"
                )
            except (
                Exception
            ) as exc:  # a broken partner module must not take the bot down
                log.error("Strategy discover error (%s): %s", mod_info.name, exc)
                continue
            for _, cls in inspect.getmembers(module, inspect.isclass):
                if (
                    issubclass(cls, BaseStrategy)
                    and cls is not BaseStrategy
                    and not inspect.isabstract(cls)
                    and cls.__module__ == module.__name__
                ):
                    instance = cls(self._context)
                    self._instances[instance.name] = instance

    def names(self) -> List[str]:
        return list(self._instances)

    def get(self, name: str) -> BaseStrategy:
        try:
            return self._instances[name]
        except KeyError:
            raise KeyError(f"Unknown strategy: {name}") from None

    def items(self) -> Iterator[Tuple[str, BaseStrategy]]:
        return iter(self._instances.items())

    def __len__(self) -> int:
        return len(self._instances)
