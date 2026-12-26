"""Classic Bearish Flag (bearish continuation) - Scalper Optimized."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..base import BasePattern
from ..models import PatternMatch, PatternPoint
from ..utils import atr, pivots


def _seg(
    i0: int,
    i1: int,
    df: pd.DataFrame,
    price_a: float,
    price_b: float,
    *,
    color: str = "#ef4444",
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


class BearishFlag(BasePattern):
    name = "BearishFlag"
    direction = "BEARISH"

    def _p(self, key: str, default):
        return getattr(self.context, key, default)

    def detect(
        self, df: pd.DataFrame, include_developing: bool = True
    ) -> list[PatternMatch]:
        df = self.validate_frame(df)
        if df.empty or len(df) < 25:
            return []

        order = self.context.pivot_order
        highs, lows = pivots(df, order)
        atr_s = atr(df)
        n = len(df)
        results: list[PatternMatch] = []

        inval_buf = float(self._p("invalidation_buffer_atr", 0.3))
        min_rr = float(self._p("min_reward_risk", 0.8))
        max_conf = self.context.max_confirmation_bars

        high_arr = df["high"].to_numpy(dtype=float)
        low_arr = df["low"].to_numpy(dtype=float)
        close_arr = df["close"].to_numpy(dtype=float)

        highs = [int(h) for h in highs]
        lows = [int(l) for l in lows]

        for p_pos in range(len(lows) - 1):
            l1, l2 = lows[p_pos], lows[p_pos + 1]
            span = l2 - l1
            if span < 3 or span > 15:
                continue

            sub_highs = [h for h in highs if l1 < h < l2]
            if not sub_highs:
                continue
            pole_top_idx = max(sub_highs, key=lambda h: high_arr[h])

            lp1 = float(low_arr[l1])
            hp_top = float(high_arr[pole_top_idx])
            pole_height = hp_top - lp1
            if pole_height <= 0:
                continue

            atr_ref = float(atr_s.iloc[l2]) if pd.notna(atr_s.iloc[l2]) else 1.0
            invalidation = hp_top + atr_ref * inval_buf
            target = lp1 - pole_height

            search_from = l2 + 1
            search_to = min(n, l2 + max_conf + 1)

            confirm = None
            invalidated = False
            for idx in range(search_from, search_to):
                cl = close_arr[idx]
                if cl > invalidation:
                    invalidated = True
                    break
                if cl < lp1:
                    confirm = idx
                    break

            if (
                invalidated
                or (confirm is None and search_to < n)
                or (confirm is None and not include_developing)
            ):
                continue

            entry_ref = float(close_arr[confirm]) if confirm is not None else lp1
            risk = invalidation - entry_ref
            reward = entry_ref - target
            if risk <= 0 or reward <= 0 or (min_rr > 0 and (reward / risk) < min_rr):
                continue

            known_idx = int(min(max(confirm if confirm else 0, l2 + order), n - 1))
            status = "CONFIRMED" if confirm is not None else "DEVELOPING"

            points = [
                PatternPoint(
                    pole_top_idx, self._time(df.index[pole_top_idx]), hp_top, "POLE_TOP"
                ),
                PatternPoint(l1, self._time(df.index[l1]), lp1, "POLE_BASE_FLAG_START"),
                PatternPoint(
                    l2, self._time(df.index[l2]), float(low_arr[l2]), "FLAG_END"
                ),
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

            # Clean visual rendering matching AscendingTriangle segment configuration
            lines = [
                _seg(pole_top_idx, l1, df, hp_top, lp1, color="#ef4444", width=3),
                _seg(
                    l1,
                    l2,
                    df,
                    float(high_arr[l1]),
                    float(high_arr[l2]),
                    color="#3b82f6",
                    width=2,
                    dashed=True,
                ),
                _seg(
                    l1,
                    l2,
                    df,
                    lp1,
                    float(low_arr[l2]),
                    color="#3b82f6",
                    width=2,
                    dashed=True,
                ),
                _seg(
                    l2,
                    min(n - 1, l2 + 10),
                    df,
                    target,
                    target,
                    color="#ef4444",
                    width=2,
                    dashed=True,
                ),
            ]

            results.append(
                PatternMatch(
                    pattern=self.name,
                    direction=self.direction,
                    status=status,
                    confidence=82,
                    start_index=max(0, pole_top_idx - 2),
                    end_index=min(n - 1, l2 + 5),
                    confirmation_index=confirm,
                    points=points,
                    lines=lines,
                    neckline={"x1": l1, "y1": lp1, "x2": l2, "y2": lp1},
                    breakout_price=float(close_arr[confirm]) if confirm else None,
                    target=float(target),
                    invalidation=float(invalidation),
                    detected_at=self._time(df.index[known_idx]),
                    weight=self.context.weight,
                )
            )

        return results
