"""The ONE gateway to the MetaTrader5 package.

* initialised once per process (see ``ServiceContainer``)
* every call is serialised with a lock - the MT5 module is not documented as thread-safe and
  the control process serves web + Telegram threads from the same connection
* the ``MetaTrader5`` import is lazy, so analytics/web code can be imported and unit-tested on
  machines without MT5 (inject a fake via ``module=``)
"""

from __future__ import annotations

import importlib
import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from types import ModuleType
from typing import Any, Dict, List, Optional, Sequence

from velarbot.config.settings import Mt5Settings

log = logging.getLogger(__name__)

_TIMEFRAME_ATTRS = {
    "M1": "TIMEFRAME_M1",
    "M5": "TIMEFRAME_M5",
    "M15": "TIMEFRAME_M15",
    "M30": "TIMEFRAME_M30",
    "H1": "TIMEFRAME_H1",
    "H4": "TIMEFRAME_H4",
    "D1": "TIMEFRAME_D1",
    "W1": "TIMEFRAME_W1",
    "MN1": "TIMEFRAME_MN1",
}

_COMMON_ALIASES: Dict[str, List[str]] = {
    "US30": ["DJ30", "USA30", "US30Cash", "WS30", "WALLSTREET30"],
    "DJ30": ["US30", "USA30", "US30Cash"],
    "USOIL": ["XTIUSD", "WTI", "USOUSD", "CL", "OIL", "USOILCash"],
    "UKOIL": ["XBRUSD", "BRENT", "UKOILCash"],
    "NAS100": ["USTEC", "US100", "NDX", "NAS100Cash", "USTECH"],
    "SPX500": ["US500", "SP500", "USA500"],
    "GER40": ["DE40", "GER30", "DE30", "DAX40", "DAX"],
    "XAUUSD": ["GOLD"],
    "XAGUSD": ["SILVER"],
    "BTCUSD": ["BITCOIN"],
}


class MT5Client:
    def __init__(self, settings: Mt5Settings, module: Optional[ModuleType] = None):
        self._settings = settings
        self._module = module
        self._lock = threading.RLock()
        self.connected = False
        self._resolved_symbols: Dict[str, str] = {}

    # ------------------------------------------------------------ module access
    @property
    def api(self) -> ModuleType:
        """The raw MetaTrader5 module - use it for constants only (ORDER_TYPE_BUY, ...)."""
        if self._module is None:
            self._module = importlib.import_module("MetaTrader5")
        return self._module

    # ------------------------------------------------------------ lifecycle
    def _init_kwargs(self) -> Dict[str, Any]:
        kwargs: Dict[str, Any] = {}
        s = self._settings
        if s.path:
            kwargs["path"] = s.path
        if s.login:
            kwargs.update(login=s.login, password=s.password, server=s.server)
        return kwargs

    def connect(self) -> bool:
        """Initialise the terminal link. Idempotent."""
        with self._lock:
            if not self.api.initialize(**self._init_kwargs()):
                log.error("MT5 initialize() failed: %s", self.api.last_error())
                self.connected = False
                return False
            self.connected = True
            acc = self.api.account_info()
            log.info("Connected to MT5 | Account: %s", acc.login if acc else "?")
            return True

    def shutdown(self) -> None:
        with self._lock:
            try:
                self.api.shutdown()
            except Exception:
                pass
            self.connected = False

    def reinitialize(self) -> bool:
        with self._lock:
            try:
                self.api.shutdown()
            except Exception:
                pass
            return self.api.initialize(**self._init_kwargs())

    # ------------------------------------------------------------ health
    def terminal_info(self):
        with self._lock:
            return self.api.terminal_info()

    def ipc_alive(self) -> bool:
        """terminal_info() is None once the Python<->terminal IPC link has died."""
        return self.terminal_info() is not None

    def broker_connected(self) -> bool:
        """IPC alive AND terminal connected to the broker (instant, no network)."""
        info = self.terminal_info()
        return info is not None and bool(info.connected)

    def ensure_connected(self, retries: int = 3, delay_sec: float = 2.0) -> bool:
        if self.ipc_alive():
            return True
        log.warning("MT5 connection appears down (no IPC) - attempting to reconnect...")
        for attempt in range(1, retries + 1):
            with self._lock:
                if self.api.initialize(**self._init_kwargs()) and self.ipc_alive():
                    log.info("Reconnected to MT5 (attempt %s).", attempt)
                    return True
            time.sleep(delay_sec)
        log.error(
            "Could not reconnect to MT5 after %s attempts. Is the terminal open and logged in?",
            retries,
        )
        return False

    def last_error(self):
        with self._lock:
            return self.api.last_error()

    # ------------------------------------------------------------ account
    def account_info(self):
        with self._lock:
            return self.api.account_info()

    def account_snapshot(self) -> Dict[str, Any]:
        info = self.account_info()
        if info is None:
            return {"balance": 0.0, "equity": 0.0, "margin": 0.0, "free_margin": 0.0}
        return {
            "login": getattr(info, "login", None),
            "server": getattr(info, "server", ""),
            "currency": getattr(info, "currency", ""),
            "leverage": getattr(info, "leverage", None),
            "balance": round(float(info.balance), 2),
            "equity": round(float(info.equity), 2),
            "margin": round(float(info.margin), 2),
            "free_margin": round(float(info.margin_free), 2),
        }

    # ------------------------------------------------------------ market data
    def symbol_select(self, symbol: str, enable: bool = True) -> bool:
        with self._lock:
            return bool(self.api.symbol_select(symbol, enable))

    def symbol_info(self, symbol: str):
        with self._lock:
            return self.api.symbol_info(symbol)

    def tick(self, symbol: str):
        with self._lock:
            return self.api.symbol_info_tick(symbol)

    def _ensure_symbol(self, symbol: str) -> str:
        """Find and select broker symbol, testing aliases/suffixes if needed."""
        if symbol in self._resolved_symbols:
            cached = self._resolved_symbols[symbol]
            info = self.api.symbol_info(cached)
            if info is not None:
                if not getattr(info, "visible", True):
                    self.api.symbol_select(cached, True)
                return cached

        # Generate candidates to probe
        candidates = [symbol]
        base = symbol.split(".")[0].rstrip("m").rstrip("_").upper()
        if base != symbol:
            candidates.append(base)
            candidates.append(f"{base}.m")

        aliases = _COMMON_ALIASES.get(base, [])
        for alias in aliases:
            candidates.append(alias)
            candidates.append(f"{alias}.m")

        # Deduplicate while preserving order
        seen = set()
        unique_candidates = []
        for c in candidates:
            if c not in seen:
                seen.add(c)
                unique_candidates.append(c)

        for cand in unique_candidates:
            info = self.api.symbol_info(cand)
            if info is not None:
                if not self.api.symbol_select(cand, True):
                    error = self.api.last_error()
                    log.warning("Could not select MT5 symbol %s: %s", cand, error)
                    continue
                self._resolved_symbols[symbol] = cand
                if cand != symbol:
                    log.info("Resolved symbol '%s' -> broker symbol '%s'", symbol, cand)
                return cand

        error = self.api.last_error()
        raise RuntimeError(f"MT5 symbol '{symbol}' was not found. MT5 error: {error}")

    def copy_rates(self, symbol: str, timeframe: str, bars: int, start_pos: int = 1):
        """Return the latest candles for a broker symbol (selected in Market Watch first)."""
        if timeframe not in _TIMEFRAME_ATTRS:
            raise ValueError(f"Unsupported timeframe: {timeframe}")
        tf = getattr(self.api, _TIMEFRAME_ATTRS[timeframe])
        with self._lock:
            resolved = self._ensure_symbol(symbol)
            rates = self.api.copy_rates_from_pos(resolved, tf, start_pos, bars)
            if rates is None:
                error = self.api.last_error()
                raise RuntimeError(
                    f"MT5 returned no rates for {resolved} {timeframe}. MT5 error: {error}"
                )
            return rates

    def copy_rates_range(
        self,
        symbol: str,
        timeframe: str,
        date_from: datetime,
        date_to: datetime,
        chunk_days: int = 90,
    ):
        """Historical candles via MT5 copy_rates_range, fetched in chunks and concatenated.

        ``date_from`` / ``date_to`` should be timezone-aware UTC (or naive treated as UTC).
        Returns a numpy structured array compatible with ``pd.DataFrame(rates)``.
        """
        import numpy as np

        if timeframe not in _TIMEFRAME_ATTRS:
            raise ValueError(f"Unsupported timeframe: {timeframe}")
        tf = getattr(self.api, _TIMEFRAME_ATTRS[timeframe])

        if date_from.tzinfo is None:
            date_from = date_from.replace(tzinfo=timezone.utc)
        if date_to.tzinfo is None:
            date_to = date_to.replace(tzinfo=timezone.utc)
        if date_from > date_to:
            raise ValueError("date_from must be <= date_to")

        chunk = max(1, int(chunk_days))
        pieces = []
        cursor = date_from
        with self._lock:
            resolved = self._ensure_symbol(symbol)
            while cursor <= date_to:
                end = min(cursor + timedelta(days=chunk), date_to)
                # MT5 expects naive datetimes in many builds; pass as-is without tz for the API
                a = cursor.replace(tzinfo=None)
                b = end.replace(tzinfo=None)
                rates = self.api.copy_rates_range(resolved, tf, a, b)
                if rates is not None and len(rates) > 0:
                    pieces.append(rates)
                cursor = end + timedelta(seconds=1)

        if not pieces:
            return None
        if len(pieces) == 1:
            return pieces[0]
        combined = np.concatenate(pieces)
        _, uniq_idx = np.unique(combined["time"], return_index=True)
        return combined[np.sort(uniq_idx)]

    def copy_rates_deep(
        self,
        symbol: str,
        timeframe: str,
        since_year: int = 2020,
        max_bars: int = 500_000,
    ):
        """Overcomes single-call MT5 history caps via positional pagination + backward range chunks."""
        import numpy as np

        if timeframe not in _TIMEFRAME_ATTRS:
            raise ValueError(f"Unsupported timeframe: {timeframe}")
        tf = getattr(self.api, _TIMEFRAME_ATTRS[timeframe], None)
        if tf is None:
            raise ValueError(f"MT5 API lacks timeframe constant for {timeframe}")

        earliest_dt = datetime(since_year, 1, 1)
        earliest_epoch = int(
            datetime(since_year, 1, 1, tzinfo=timezone.utc).timestamp()
        )
        chunk_days_map = {
            "M1": 90,
            "M5": 180,
            "M15": 365,
            "M30": 365,
            "H1": 730,
            "H4": 1825,
            "D1": 3650,
            "W1": 3650,
            "MN1": 3650,
        }
        chunk_days = chunk_days_map.get(timeframe.upper(), 180)
        pieces = []

        with self._lock:
            resolved = self._ensure_symbol(symbol)
            pos = 0
            batch = 50_000
            oldest_ts = None
            while pos < max_bars:
                r_pos = self.api.copy_rates_from_pos(resolved, tf, pos, batch)
                if r_pos is None or len(r_pos) == 0:
                    break
                pieces.append(r_pos)
                cur_oldest = int(r_pos[0]["time"])
                if oldest_ts is not None and cur_oldest >= oldest_ts:
                    break
                oldest_ts = cur_oldest
                if oldest_ts <= earliest_epoch or len(r_pos) < batch:
                    break
                pos += len(r_pos)

            if hasattr(self.api, "copy_rates_range") and (
                oldest_ts is None or oldest_ts > earliest_epoch + 86400 * 7
            ):
                cursor_end = (
                    datetime.fromtimestamp(oldest_ts, tz=timezone.utc).replace(
                        tzinfo=None
                    )
                    if oldest_ts is not None
                    else datetime.now(timezone.utc).replace(tzinfo=None)
                    + timedelta(hours=4)
                )
                empty_streak = 0
                while cursor_end > earliest_dt and empty_streak < 3:
                    cursor_start = max(
                        earliest_dt, cursor_end - timedelta(days=chunk_days)
                    )
                    r_rng = self.api.copy_rates_range(
                        resolved, tf, cursor_start, cursor_end
                    )
                    if r_rng is not None and len(r_rng) > 0:
                        pieces.append(r_rng)
                        empty_streak = 0
                    else:
                        empty_streak += 1
                    cursor_end = cursor_start - timedelta(seconds=1)

        if not pieces:
            return None
        combined = np.concatenate(pieces) if len(pieces) > 1 else pieces[0]
        _, uniq_idx = np.unique(combined["time"], return_index=True)
        combined = combined[np.sort(uniq_idx)]
        return combined[np.argsort(combined["time"])]

    def detect_broker_utc_offset(
        self,
        probe_symbols: Sequence[str] = ("EURUSD.m", "XAUUSD.m", "BTCUSD.m"),
        default: float = 2.0,
    ) -> float:
        """Dynamically verify live broker server clock offset vs real UTC (handles EET UTC+2 vs EEST UTC+3 DST)."""
        now_utc = time.time()
        diffs = []
        with self._lock:
            for sym in probe_symbols:
                try:
                    tk = self.api.symbol_info_tick(sym)
                    if tk is not None and getattr(tk, "time", 0) > 0:
                        diff_hr = (float(tk.time) - now_utc) / 3600.0
                        # Only trust ticks arrived within the last 15 minutes (active trading session)
                        if (
                            -12.0 <= diff_hr <= 14.0
                            and abs(diff_hr - round(diff_hr * 2.0) / 2.0) < 0.25
                        ):
                            diffs.append(round(diff_hr * 2.0) / 2.0)
                except Exception:
                    pass
        if diffs:
            diffs.sort()
            return float(diffs[len(diffs) // 2])
        return float(default)

    # ------------------------------------------------------------ trading
    def positions(self, ticket: Optional[int] = None):
        with self._lock:
            if ticket is not None:
                return self.api.positions_get(ticket=ticket)
            return self.api.positions_get()

    def order_send(self, request: Dict[str, Any]):
        with self._lock:
            return self.api.order_send(request)

    # ------------------------------------------------------------ history
    def history_deals(
        self,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        position: Optional[int] = None,
    ) -> Sequence:
        with self._lock:
            if position is not None:
                return self.api.history_deals_get(position=position) or ()
            return self.api.history_deals_get(date_from, date_to) or ()

    def history_orders(self, date_from: datetime, date_to: datetime) -> Sequence:
        with self._lock:
            return self.api.history_orders_get(date_from, date_to) or ()

    def list_symbols(self) -> List:
        with self._lock:
            return list(self.api.symbols_get() or [])
