"""Classic Ascending Triangle (bullish continuation) - Scalper Optimized."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..base import BasePattern
from ..models import PatternMatch, PatternPoint
from ..utils import atr, clamp_score, pivots


def _seg(
    i0: int,
    i1: int,
    df: pd.DataFrame,
    price_a: float,
    price_b: float,
    *,
    color: str = "#22c55e",
    width: int = 2,
    dashed: bool = False,
) -> dict:
    a = int(max(0, min(i0, len(df) - 1)))
    b = int(max(0, min(i1, len(df) - 1)))
    return {
        "color": color,
        "width": width,
        "style": "dashed" if dashed else "solid",
        "points": [
            {
                "index": a,
                "time": int(pd.Timestamp(df.index[a]).timestamp()),
                "price": float(price_a),
            },
            {
                "index": b,
                "time": int(pd.Timestamp(df.index[b]).timestamp()),
                "price": float(price_b),
            },
        ],
    }


class AscendingTriangle(BasePattern):
    name = "AscendingTriangle"
    direction = "BULLISH"

    def _p(self, key: str, default):
        return getattr(self.context, key, default)

    def detect(
        self, df: pd.DataFrame, include_developing: bool = True
    ) -> list[PatternMatch]:
        df = self.validate_frame(df)
        if df.empty or len(df) < 40:
            return []

        order = self.context.pivot_order
        highs, lows = pivots(df, order)
        atr_s = atr(df)
        n = len(df)
        results: list[PatternMatch] = []

        tol = float(self._p("flat_tolerance_pct", 0.008))
        inval_buf = float(self._p("invalidation_buffer_atr", 0.3))
        min_rr = float(self._p("min_reward_risk", 0.8))
        max_conf = self.context.max_confirmation_bars

        high_arr = df["high"].to_numpy(dtype=float)
        low_arr = df["low"].to_numpy(dtype=float)
        close_arr = df["close"].to_numpy(dtype=float)

        highs = [int(h) for h in highs]
        lows = [int(l) for l in lows]

        for p_pos in range(len(highs) - 1):
            h1, h2 = highs[p_pos], highs[p_pos + 1]
            if h2 - h1 < self.context.min_separation or h2 - h1 > self.context.max_span:
                continue

            hp1, hp2 = float(high_arr[h1]), float(high_arr[h2])
            if abs(hp1 - hp2) / ((hp1 + hp2) / 2.0) > tol:
                continue

            res_level = (hp1 + hp2) / 2.0
            sub_lows = [l for l in lows if h1 < l < h2]
            if len(sub_lows) < 2:
                continue

            l1, l2 = sub_lows[0], sub_lows[-1]
            lp1, lp2 = float(low_arr[l1]), float(low_arr[l2])
            if lp2 <= lp1:  # Must have rising lows
                continue

            atr_ref = float(atr_s.iloc[h2]) if pd.notna(atr_s.iloc[h2]) else 1.0
            invalidation = lp2 - atr_ref * inval_buf
            height = res_level - lp1
            target = res_level + height

            search_from = h2 + 1
            search_to = min(n, h2 + max_conf + 1)

            confirm = None
            invalidated = False
            for i in range(search_from, search_to):
                cl = close_arr[i]
                if cl < invalidation:
                    invalidated = True
                    break
                if cl > res_level:
                    confirm = i
                    break

            if (
                invalidated
                or (confirm is None and search_to < n)
                or (confirm is None and not include_developing)
            ):
                continue

            entry_ref = float(close_arr[confirm]) if confirm is not None else res_level
            risk = entry_ref - invalidation
            reward = target - entry_ref
            if risk <= 0 or reward <= 0 or (min_rr > 0 and (reward / risk) < min_rr):
                continue

            known_idx = int(min(max(confirm if confirm else 0, h2 + order), n - 1))
            status = "CONFIRMED" if confirm is not None else "DEVELOPING"

            points = [
                PatternPoint(h1, self._time(df.index[h1]), hp1, "RESISTANCE_1"),
                PatternPoint(l1, self._time(df.index[l1]), lp1, "SUPPORT_LOW_1"),
                PatternPoint(h2, self._time(df.index[h2]), hp2, "RESISTANCE_2"),
                PatternPoint(l2, self._time(df.index[l2]), lp2, "SUPPORT_LOW_2"),
            ]
            if confirm is not None:
                points.append(
                    PatternPoint(
                        confirm,
                        self._time(df.index[confirm]),
                        float(close_arr[confirm]),
                        "BREAKOUT",
                    )
                )

            lines = [
                _seg(h1, h2, df, hp1, hp2, color="#22c55e", width=2),
                _seg(l1, h2, df, lp1, res_level, color="#3b82f6", width=2, dashed=True),
                _seg(
                    h2,
                    min(n - 1, h2 + 10),
                    df,
                    target,
                    target,
                    color="#22c55e",
                    width=2,
                    dashed=True,
                ),
            ]

            results.append(
                PatternMatch(
                    pattern=self.name,
                    direction=self.direction,
                    status=status,
                    confidence=75,
                    start_index=max(0, h1 - 2),
                    end_index=min(n - 1, h2 + 5),
                    confirmation_index=confirm,
                    points=points,
                    lines=lines,
                    neckline={"x1": h1, "y1": res_level, "x2": h2, "y2": res_level},
                    breakout_price=float(close_arr[confirm]) if confirm else None,
                    target=float(target),
                    invalidation=float(invalidation),
                    detected_at=self._time(df.index[known_idx]),
                    weight=self.context.weight,
                )
            )

        return results
