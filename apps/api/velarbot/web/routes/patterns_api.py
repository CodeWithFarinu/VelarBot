"""Pattern detection API: live state, history, backtest, occurrence chart windows."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import pandas as pd
from flask import Blueprint, jsonify, request

from velarbot.patterns.backtest import PatternBacktester
from velarbot.web.routes._common import services

bp = Blueprint("patterns_api", __name__, url_prefix="/api/patterns")

_TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")


def _parse_dt(raw: Optional[str], end_of_day: bool = False) -> Optional[datetime]:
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
            dt = datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
            if fmt == "%Y-%m-%d" and end_of_day:
                dt = dt.replace(hour=23, minute=59, second=59)
            return dt
        except ValueError:
            continue
    raise ValueError(f"Invalid date: {raw!r} (use YYYY-MM-DD)")


def _df_candles(df: pd.DataFrame) -> list[dict[str, Any]]:
    out = []
    for ts, row in df.iterrows():
        out.append(
            {
                "time": int(pd.Timestamp(ts).timestamp()),
                "open": float(row.open),
                "high": float(row.high),
                "low": float(row.low),
                "close": float(row.close),
                "volume": float(row.volume)
                if "volume" in row and pd.notna(row.volume)
                else 0.0,
            }
        )
    return out


@bp.get("/live")
def live():
    return jsonify(services().patterns.latest())


@bp.get("/symbols")
def symbols():
    """Symbols available on the connected MT5 terminal (source of truth)."""
    client = services().mt5
    visible_only = request.args.get("visible", "1") != "0"
    try:
        if not client.ipc_alive():
            client.connect()
        raw_symbols = client.list_symbols()
        result = []
        for s in raw_symbols:
            name = getattr(s, "name", "") or ""
            if not name:
                continue
            vis = bool(getattr(s, "visible", False))
            if visible_only and not vis:
                continue
            result.append(
                {
                    "name": name,
                    "description": getattr(s, "description", "") or "",
                    "visible": vis,
                    "trade_mode": getattr(s, "trade_mode", None),
                    "path": getattr(s, "path", "") or "",
                }
            )
        result.sort(key=lambda x: x["name"])
        return jsonify(
            {"symbols": result, "count": len(result), "visible_only": visible_only}
        )
    except Exception as exc:
        return jsonify({"symbols": [], "count": 0, "error": str(exc)}), 503


@bp.get("/data")
def data():
    """Live / recent bars + pattern detections. Symbol is the exact MT5 name."""
    c = services()
    symbol = (request.args.get("symbol") or "").strip() or c.settings.catalog.symbols[0]
    timeframe = (request.args.get("timeframe") or "M15").upper()
    if timeframe not in _TIMEFRAMES:
        return jsonify(error=f"Unsupported timeframe: {timeframe}"), 400
    bars = max(80, min(int(request.args.get("bars", 300)), 5000))
    selected = request.args.get("pattern", "ALL")
    if selected not in {"ALL", *c.patterns.registry.names()}:
        return jsonify(error=f"Unknown pattern: {selected}"), 400
    try:
        if not c.mt5.ipc_alive():
            c.mt5.connect()
        df = c.feed.candles(symbol, timeframe, bars, broker_symbol=True)
        result = c.patterns.analyze(df)
        if selected != "ALL":
            result["patterns"] = [
                p for p in result["patterns"] if p["pattern"] == selected
            ]
        return jsonify(
            symbol=symbol,
            timeframe=timeframe,
            bars=len(df),
            candles=_df_candles(df),
            **result,
        )
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception as exc:
        return jsonify(error=str(exc)), 503


_TF_SECONDS = {
    "M1": 60,
    "M5": 300,
    "M15": 900,
    "M30": 1800,
    "H1": 3600,
    "H4": 14400,
    "D1": 86400,
}


@bp.get("/history")
def history():
    """Date-range OHLCV from MT5 (chunked). For long research windows and chart pan-left load.

    Modes:
      - from + to  → explicit range
      - before (unix sec) + bars → bars ending before that timestamp (infinite scroll left)
    """
    c = services()
    symbol = (request.args.get("symbol") or "").strip()
    if not symbol:
        return jsonify(error="symbol is required"), 400
    timeframe = (request.args.get("timeframe") or "M15").upper()
    if timeframe not in _TIMEFRAMES:
        return jsonify(error=f"Unsupported timeframe: {timeframe}"), 400
    try:
        if not c.mt5.ipc_alive():
            c.mt5.connect()

        before_raw = request.args.get("before")
        if before_raw not in (None, ""):
            # Load older candles ending just before ``before`` (for chart scroll-left).
            before_ts = int(float(before_raw))
            n = max(50, min(int(request.args.get("bars", 500)), 5000))
            step = _TF_SECONDS[timeframe]
            date_to = datetime.fromtimestamp(before_ts - step, tz=timezone.utc)
            date_from = date_to - timedelta(seconds=step * n * 1.15)
            df = c.feed.candles_range(
                symbol, timeframe, date_from, date_to, broker_symbol=True
            )
            # Keep only bars strictly older than ``before``
            if not df.empty:
                cutoff = pd.Timestamp(before_ts, unit="s")
                df = df[df.index < cutoff].tail(n)
        else:
            date_to = _parse_dt(
                request.args.get("to"), end_of_day=True
            ) or datetime.now(timezone.utc)
            date_from = _parse_dt(request.args.get("from")) or (
                date_to - timedelta(days=30)
            )
            if date_from > date_to:
                return jsonify(error="'from' must be before 'to'"), 400
            df = c.feed.candles_range(
                symbol, timeframe, date_from, date_to, broker_symbol=True
            )

        return jsonify(
            symbol=symbol,
            timeframe=timeframe,
            bars=len(df),
            candles=_df_candles(df),
            oldest=int(df.index[0].timestamp()) if len(df) else None,
            newest=int(df.index[-1].timestamp()) if len(df) else None,
        )
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception as exc:
        return jsonify(error=str(exc)), 503


@bp.get("/backtest")
@bp.post("/backtest")
def backtest():
    """Run detectors over a date range (or last N bars) and return occurrences + trades."""
    c = services()
    args = (
        request.args
        if request.method == "GET"
        else (request.get_json(silent=True) or {})
    )
    # merge query string overrides for POST
    if request.method == "POST":
        for k in request.args:
            args.setdefault(k, request.args.get(k))

    symbol = str(args.get("symbol") or "").strip()
    if not symbol:
        return jsonify(error="symbol is required"), 400
    timeframe = str(args.get("timeframe") or "M15").upper()
    if timeframe not in _TIMEFRAMES:
        return jsonify(error=f"Unsupported timeframe: {timeframe}"), 400
    selected = str(args.get("pattern") or "ALL")
    if selected not in {"ALL", *c.patterns.registry.names()}:
        return jsonify(error=f"Unknown pattern: {selected}"), 400
    max_hold = int(args.get("max_hold") or 100)
    pad = int(args.get("pad") or 80)

    try:
        if not c.mt5.ipc_alive():
            c.mt5.connect()
        date_from = _parse_dt(str(args.get("from") or ""))
        date_to = _parse_dt(str(args.get("to") or ""), end_of_day=True)
        if date_from and date_to:
            df = c.feed.candles_range(
                symbol, timeframe, date_from, date_to, broker_symbol=True
            )
        else:
            bars = max(80, min(int(args.get("bars") or 2000), 20000))
            df = c.feed.candles(symbol, timeframe, bars, broker_symbol=True)

        pattern_name = None if selected == "ALL" else selected
        result = PatternBacktester(c.patterns).run(
            df,
            pattern=pattern_name,
            max_hold_bars=max_hold,
            symbol=symbol,
            timeframe=timeframe,
            pad_bars=pad,
        )
        # attach full candle series so client can slice windows without another round-trip
        result["candles"] = _df_candles(df)
        result["pattern_filter"] = selected
        return jsonify(result)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception as exc:
        return jsonify(error=str(exc)), 503


@bp.get("/occurrence")
def occurrence_view():
    """Return a candle window + one occurrence's geometry for the chart panel.

    Query: symbol, timeframe, from_index, to_index (or from/to times), plus optional
    occurrence fields re-posted as JSON body on POST for large geometry.
    Prefer calling after /backtest which already embeds geometry in each occurrence.
    """
    c = services()
    symbol = (request.args.get("symbol") or "").strip()
    timeframe = (request.args.get("timeframe") or "M15").upper()
    if not symbol:
        return jsonify(error="symbol is required"), 400
    try:
        if not c.mt5.ipc_alive():
            c.mt5.connect()
        # Prefer index window on a fresh fetch of enough bars if times given
        date_from = _parse_dt(request.args.get("from"))
        date_to = _parse_dt(request.args.get("to"), end_of_day=True)
        if date_from and date_to:
            df = c.feed.candles_range(
                symbol, timeframe, date_from, date_to, broker_symbol=True
            )
        else:
            bars = max(80, min(int(request.args.get("bars", 2000)), 20000))
            df = c.feed.candles(symbol, timeframe, bars, broker_symbol=True)
            i0 = int(request.args.get("from_index", 0))
            i1 = int(request.args.get("to_index", len(df) - 1))
            i0 = max(0, min(i0, len(df) - 1))
            i1 = max(i0, min(i1, len(df) - 1))
            df = df.iloc[i0 : i1 + 1]
        return jsonify(
            symbol=symbol, timeframe=timeframe, bars=len(df), candles=_df_candles(df)
        )
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception as exc:
        return jsonify(error=str(exc)), 503
