"""Trade filters: parsed from query-string / JSON, applied to Trade lists, echoed back to the UI."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

PRESETS = ("today", "yesterday", "7d", "30d", "90d", "mtd", "ytd", "1y", "all")
OUTCOMES = ("win", "loss", "breakeven")
DIRECTIONS = ("LONG", "SHORT")
SOURCES = ("bot", "manual")


def _csv(value: Any) -> Tuple[str, ...]:
    """'A,B' / ['A','B'] / 'A' -> ('A','B')."""
    if value is None or value == "":
        return ()
    if isinstance(value, str):
        value = value.split(",")
    return tuple(v.strip() for v in value if str(v).strip())


def _parse_dt(raw: str, end_of_day: bool = False) -> Optional[datetime]:
    raw = (raw or "").strip()
    if not raw:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d",
    ):
        try:
            dt = datetime.strptime(raw, fmt)
        except ValueError:
            continue
        if fmt == "%Y-%m-%d" and end_of_day:
            dt = dt.replace(hour=23, minute=59, second=59)
        return dt
    raise ValueError(f"Invalid date: {raw!r} (use YYYY-MM-DD)")


def preset_range(
    preset: str, now: datetime
) -> Tuple[Optional[datetime], Optional[datetime]]:
    """Date range for a named preset, in broker time. ``(None, None)`` means 'all history'."""
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if preset == "today":
        return midnight, None
    if preset == "yesterday":
        return midnight - timedelta(days=1), midnight - timedelta(seconds=1)
    if preset in ("7d", "30d", "90d"):
        return midnight - timedelta(days=int(preset[:-1]) - 1), None
    if preset == "1y":
        return midnight - timedelta(days=364), None
    if preset == "mtd":
        return midnight.replace(day=1), None
    if preset == "ytd":
        return midnight.replace(month=1, day=1), None
    if preset == "all":
        return None, None
    raise ValueError(f"Unknown preset: {preset!r}")


@dataclass(frozen=True)
class TradeFilter:
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    preset: Optional[str] = None
    symbols: Tuple[str, ...] = ()
    strategies: Tuple[str, ...] = ()
    directions: Tuple[str, ...] = ()
    outcomes: Tuple[str, ...] = ()
    sources: Tuple[str, ...] = ()
    exit_reasons: Tuple[str, ...] = ()

    # ---- construction ------------------------------------------------------
    @classmethod
    def from_args(
        cls, args: Mapping[str, Any], now: datetime, default_preset: str = "90d"
    ) -> "TradeFilter":
        """Build from a flat mapping (Flask ``request.args`` or a JSON body).

        Recognised keys: ``preset``, ``from``, ``to``, ``symbol``, ``strategy``, ``direction``,
        ``outcome``, ``source``, ``exit_reason`` (comma separated or repeated).
        """

        def get_multi(key: str) -> Tuple[str, ...]:
            getlist = getattr(args, "getlist", None)
            raw = getlist(key) if getlist else [args.get(key)]
            out: List[str] = []
            for item in raw:
                out.extend(_csv(item))
            return tuple(out)

        date_from = _parse_dt(str(args.get("from") or ""))
        date_to = _parse_dt(str(args.get("to") or ""), end_of_day=True)
        preset = str(args.get("preset") or "").strip().lower() or None

        if date_from is None and date_to is None:
            preset = preset or default_preset
            date_from, date_to = preset_range(preset, now)
        else:
            preset = None  # explicit dates win

        directions = tuple(d.upper() for d in get_multi("direction"))
        outcomes = tuple(o.lower() for o in get_multi("outcome"))
        sources = tuple(s.lower() for s in get_multi("source"))
        for value, allowed, label in (
            (directions, DIRECTIONS, "direction"),
            (outcomes, OUTCOMES, "outcome"),
            (sources, SOURCES, "source"),
        ):
            bad = [v for v in value if v not in allowed]
            if bad:
                raise ValueError(
                    f"Invalid {label}: {', '.join(bad)} (allowed: {', '.join(allowed)})"
                )
        if date_from and date_to and date_from > date_to:
            raise ValueError("'from' must be before 'to'")

        return cls(
            date_from=date_from,
            date_to=date_to,
            preset=preset,
            symbols=tuple(s.upper() for s in get_multi("symbol")),
            strategies=get_multi("strategy"),
            directions=directions,
            outcomes=outcomes,
            sources=sources,
            exit_reasons=get_multi("exit_reason"),
        )

    # ---- matching ----------------------------------------------------------
    def matches(self, trade) -> bool:
        if self.date_from and trade.close_time < self.date_from:
            return False
        if self.date_to and trade.close_time > self.date_to:
            return False
        if self.symbols and trade.symbol.upper() not in self.symbols:
            return False
        if self.strategies and trade.strategy not in self.strategies:
            return False
        if self.directions and trade.direction not in self.directions:
            return False
        if self.outcomes and trade.outcome not in self.outcomes:
            return False
        if self.sources and trade.source not in self.sources:
            return False
        if self.exit_reasons and trade.exit_reason not in self.exit_reasons:
            return False
        return True

    def apply(self, trades: Iterable) -> List:
        return [t for t in trades if self.matches(t)]

    # ---- echo --------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        fmt = "%Y-%m-%d %H:%M:%S"
        return {
            "preset": self.preset,
            "from": self.date_from.strftime(fmt) if self.date_from else None,
            "to": self.date_to.strftime(fmt) if self.date_to else None,
            "symbol": list(self.symbols),
            "strategy": list(self.strategies),
            "direction": list(self.directions),
            "outcome": list(self.outcomes),
            "source": list(self.sources),
            "exit_reason": list(self.exit_reasons),
        }
