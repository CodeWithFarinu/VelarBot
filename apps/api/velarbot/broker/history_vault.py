"""Persistent Incremental Multi-Timeframe History Vault.

Overcomes MetaTrader 5's ``maxbars`` (e.g. 100,000 chart buffer) ceiling by
combining multi-chunk positional + range pagination with a persistent on-disk
compressed ``.npz`` archive per ``(symbol, timeframe)`` across all 8 timeframes:
M1, M5, M15, M30, H1, H4, D1, W1.

Every fetch merges new broker candles with existing stored history, deduplicates
on timestamp, and preserves historical bars permanently even after MT5 rolls
older M1/M5 bars out of its ring buffer.
"""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


class HistoryVault:
    """Thread-safe incremental OHLCV disk cache for deep multi-year history."""

    def __init__(self, vault_dir: Path | str = "var/history_vault"):
        self.vault_dir = Path(vault_dir)
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _file_for(self, symbol: str, timeframe: str) -> Path:
        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()
        return self.vault_dir / f"{clean}_{timeframe.upper()}.npz"

    def load_df(self, symbol: str, timeframe: str) -> Optional[pd.DataFrame]:
        path = self._file_for(symbol, timeframe)
        with self._lock:
            if not path.exists():
                return None
            try:
                z = np.load(path)
                df = pd.DataFrame(
                    {
                        "open": z["open"].astype(float),
                        "high": z["high"].astype(float),
                        "low": z["low"].astype(float),
                        "close": z["close"].astype(float),
                        "volume": z["volume"].astype(float),
                    },
                    index=pd.to_datetime(z["time"].astype(np.int64), unit="s"),
                )
                df.index.name = "datetime"
                return df
            except Exception as exc:
                log.debug(
                    "HistoryVault read warning (%s %s): %s", symbol, timeframe, exc
                )
                return None

    def merge_rates(self, symbol: str, timeframe: str, rates) -> pd.DataFrame:
        """Merge raw MT5 structured rates array into the vault and return full DataFrame."""
        if rates is None or len(rates) == 0:
            existing = self.load_df(symbol, timeframe)
            return (
                existing
                if existing is not None
                else pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
            )

        new_t = np.asarray(rates["time"], dtype=np.int64)
        new_o = np.asarray(rates["open"], dtype=np.float64)
        new_h = np.asarray(rates["high"], dtype=np.float64)
        new_l = np.asarray(rates["low"], dtype=np.float64)
        new_c = np.asarray(rates["close"], dtype=np.float64)
        names = getattr(rates.dtype, "names", ()) or ()
        if "tick_volume" in names:
            new_v = np.asarray(rates["tick_volume"], dtype=np.float64)
        elif "volume" in names:
            new_v = np.asarray(rates["volume"], dtype=np.float64)
        else:
            new_v = np.ones(len(new_t), dtype=np.float64)

        path = self._file_for(symbol, timeframe)
        with self._lock:
            if path.exists():
                try:
                    z = np.load(path)
                    all_t = np.concatenate([z["time"].astype(np.int64), new_t])
                    all_o = np.concatenate([z["open"].astype(np.float64), new_o])
                    all_h = np.concatenate([z["high"].astype(np.float64), new_h])
                    all_l = np.concatenate([z["low"].astype(np.float64), new_l])
                    all_c = np.concatenate([z["close"].astype(np.float64), new_c])
                    all_v = np.concatenate([z["volume"].astype(np.float64), new_v])
                except Exception:
                    all_t, all_o, all_h, all_l, all_c, all_v = (
                        new_t,
                        new_o,
                        new_h,
                        new_l,
                        new_c,
                        new_v,
                    )
            else:
                all_t, all_o, all_h, all_l, all_c, all_v = (
                    new_t,
                    new_o,
                    new_h,
                    new_l,
                    new_c,
                    new_v,
                )

            # Keep latest update for duplicate timestamps (e.g. updated last bar)
            rev_idx = np.arange(len(all_t) - 1, -1, -1)
            _, uniq_rev = np.unique(all_t[rev_idx], return_index=True)
            keep = np.sort(rev_idx[uniq_rev])
            order = keep[np.argsort(all_t[keep])]

            t_f, o_f, h_f, l_f, c_f, v_f = (
                all_t[order],
                all_o[order],
                all_h[order],
                all_l[order],
                all_c[order],
                all_v[order],
            )
            tmp = path.with_suffix(".tmp.npz")
            try:
                np.savez_compressed(
                    tmp, time=t_f, open=o_f, high=h_f, low=l_f, close=c_f, volume=v_f
                )
                os.replace(tmp, path)
            except Exception as exc:
                log.debug(
                    "HistoryVault write warning (%s %s): %s", symbol, timeframe, exc
                )

        df = pd.DataFrame(
            {"open": o_f, "high": h_f, "low": l_f, "close": c_f, "volume": v_f},
            index=pd.to_datetime(t_f, unit="s"),
        )
        df.index.name = "datetime"
        return df
