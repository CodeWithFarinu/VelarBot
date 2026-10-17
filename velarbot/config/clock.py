"""Naive-UTC clock helper (datetime.utcnow() is deprecated)."""

from datetime import datetime, timezone


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
