"""Pattern detector backtester: trades + clickable occurrences with geometry."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Optional

import pandas as pd

from .models import PatternMatch
from .service import PatternService


@dataclass
class PatternBacktestTrade:
    pattern: str
    direction: str
    confirmation_index: int
    entry: float
    target: float
    invalidation: float
    outcome: str
    exit_index: int | None
    exit_price: float | None
    r_multiple: float | None
    occurrence_id: str = ""


class PatternBacktester:
    """Backtests the detector itself, not the live execution/risk engine.

    Entry = close of the confirmation candle.
    Stop = pattern invalidation.
    Target = classical measured-move target produced by the detector.

    Also returns every confirmed **occurrence** (id + geometry + window indices)
    so the UI can list them and open the exact chart view with red lines.
    """

    def __init__(self, service: PatternService):
        self.service = service

    def run(
        self,
        df: pd.DataFrame,
        pattern: str | None = None,
        max_hold_bars: int = 100,
        symbol: str = "",
        timeframe: str = "",
        pad_bars: int = 80,
    ) -> dict[str, Any]:
        closed = df.copy()
        if len(closed) < 30:
            return {
                "trades": [],
                "occurrences": [],
                "summary": self._summary([]),
                "symbol": symbol,
                "timeframe": timeframe,
                "bars": len(closed),
            }

        trades: list[PatternBacktestTrade] = []
        occurrences: list[dict[str, Any]] = []
        detectors = (
            [self.service.registry.get(pattern)]
            if pattern
            else [x for _, x in self.service.registry.items()]
        )

        for detector in detectors:
            matches = detector.detect(closed, include_developing=False)
            for m in matches:
                if m.status != "CONFIRMED" or m.confirmation_index is None:
                    continue
                occ = self._occurrence(
                    m, closed, symbol=symbol, timeframe=timeframe, pad_bars=pad_bars
                )
                occurrences.append(occ)

                if m.breakout_price is None and m.target is None:
                    continue
                i = m.confirmation_index
                if i + 1 >= len(closed):
                    continue
                entry = float(closed["close"].iloc[i])
                target = float(m.target) if m.target is not None else entry
                stop = float(m.invalidation) if m.invalidation is not None else entry
                risk = abs(stop - entry)
                if risk <= 0:
                    continue
                outcome = "OPEN"
                exit_index = None
                exit_price = None
                r = None
                end = min(len(closed), i + 1 + max_hold_bars)
                for j in range(i + 1, end):
                    high = float(closed["high"].iloc[j])
                    low = float(closed["low"].iloc[j])
                    if m.direction == "BEARISH":
                        hit_stop = high >= stop
                        hit_target = low <= target
                        if hit_stop and hit_target:
                            outcome, exit_price, exit_index = "STOP_FIRST", stop, j
                            r = -1.0
                            break
                        if hit_target:
                            outcome, exit_price, exit_index = "TARGET", target, j
                            r = (entry - target) / risk
                            break
                        if hit_stop:
                            outcome, exit_price, exit_index = "STOP", stop, j
                            r = -1.0
                            break
                    else:  # BULLISH
                        hit_stop = low <= stop
                        hit_target = high >= target
                        if hit_stop and hit_target:
                            outcome, exit_price, exit_index = "STOP_FIRST", stop, j
                            r = -1.0
                            break
                        if hit_target:
                            outcome, exit_price, exit_index = "TARGET", target, j
                            r = (target - entry) / risk
                            break
                        if hit_stop:
                            outcome, exit_price, exit_index = "STOP", stop, j
                            r = -1.0
                            break
                trades.append(
                    PatternBacktestTrade(
                        m.pattern,
                        m.direction,
                        i,
                        entry,
                        target,
                        stop,
                        outcome,
                        exit_index,
                        exit_price,
                        r,
                        occurrence_id=occ["id"],
                    )
                )
                occ["outcome"] = outcome
                occ["r_multiple"] = None if r is None else round(float(r), 4)
                occ["entry"] = entry
                occ["exit_index"] = exit_index
                occ["exit_price"] = exit_price

        occurrences.sort(
            key=lambda o: o.get("confirmation_time") or o.get("end_time") or ""
        )
        return {
            "trades": [asdict(t) for t in trades],
            "occurrences": occurrences,
            "summary": self._summary(trades),
            "symbol": symbol,
            "timeframe": timeframe,
            "bars": len(closed),
        }

    @staticmethod
    def _ts(idx) -> Optional[int]:
        try:
            return int(pd.Timestamp(idx).timestamp())
        except Exception:
            return None

    def _occurrence(
        self,
        m: PatternMatch,
        df: pd.DataFrame,
        symbol: str,
        timeframe: str,
        pad_bars: int,
    ) -> dict[str, Any]:
        conf_i = (
            m.confirmation_index if m.confirmation_index is not None else m.end_index
        )
        conf_ts = self._ts(df.index[conf_i]) if 0 <= conf_i < len(df) else None
        start_ts = (
            self._ts(df.index[m.start_index]) if 0 <= m.start_index < len(df) else None
        )
        end_ts = self._ts(df.index[m.end_index]) if 0 <= m.end_index < len(df) else None
        oid = f"{m.pattern}-{symbol}-{timeframe}-{conf_ts or m.start_index}-{m.start_index}"
        w0 = max(0, m.start_index - pad_bars)
        w1 = min(len(df) - 1, max(m.end_index, conf_i) + pad_bars)
        payload = m.to_dict()
        payload.update(
            {
                "id": oid,
                "symbol": symbol,
                "timeframe": timeframe,
                "start_time": start_ts,
                "end_time": end_ts,
                "confirmation_time": conf_ts,
                "window_from_index": w0,
                "window_to_index": w1,
                "outcome": None,
                "r_multiple": None,
                "entry": None,
                "exit_index": None,
                "exit_price": None,
            }
        )
        return payload

    @staticmethod
    def _summary(trades: list[PatternBacktestTrade]) -> dict[str, Any]:
        closed = [t for t in trades if t.outcome not in {"OPEN"}]
        wins = sum(1 for t in closed if t.r_multiple is not None and t.r_multiple > 0)
        losses = sum(1 for t in closed if t.r_multiple is not None and t.r_multiple < 0)
        rs = [t.r_multiple for t in closed if t.r_multiple is not None]
        return {
            "trades": len(trades),
            "closed": len(closed),
            "wins": wins,
            "losses": losses,
            "win_rate_pct": round(wins / len(closed) * 100, 2) if closed else 0.0,
            "net_r": round(sum(rs), 4) if rs else 0.0,
            "avg_r": round(sum(rs) / len(rs), 4) if rs else 0.0,
        }
