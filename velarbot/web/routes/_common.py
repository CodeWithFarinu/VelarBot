"""Helpers shared by route modules."""

from __future__ import annotations

import logging
from typing import Any, Callable

from flask import current_app, jsonify

from velarbot.broker.history import HistoryUnavailable
from velarbot.container import ServiceContainer
from velarbot.runtime.supervisor import Supervisor

log = logging.getLogger(__name__)


def services() -> ServiceContainer:
    return current_app.extensions["velarbot"]


def supervisor() -> Supervisor:
    return current_app.extensions["supervisor"]


def safe(fn: Callable[[], Any], default: Any) -> Any:
    """Run ``fn``; on any failure (e.g. MT5 temporarily down) return ``default`` instead of a 500."""
    try:
        return fn()
    except Exception as exc:
        log.debug("safe(): %s", exc)
        return default


def analytics_error(exc: Exception):
    if isinstance(exc, HistoryUnavailable):
        return jsonify(error=str(exc)), 503
    if isinstance(exc, ValueError):
        return jsonify(error=str(exc)), 400
    raise exc
