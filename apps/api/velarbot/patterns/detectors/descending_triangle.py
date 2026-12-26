"""Classic Descending Triangle (bearish continuation) - Scalper Optimized."""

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


class DescendingTriangle(BasePattern):
    name = "DescendingTriangle"
    direction = "BEARISH"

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

        for l_pos in range(len(lows) - 1):
            l1, l2 = lows[l_pos], lows[l_pos + 1]
            if l2 - l1 < self.context.min_separation or l2 - l1 > self.context.max_span:
                continue

            lp1, lp2 = float(low_arr[l1]), float(low_arr[l2])
            if abs(lp1 - lp2) / ((lp1 + lp2) / 2.0) > tol:
                continue

            supp_level = (lp1 + lp2) / 2.0
            sub_highs = [h for h in highs if l1 < h < l2]
            if len(sub_highs) < 2:
                continue

            h1, h2 = sub_highs[0], sub_highs[-1]
            hp1, hp2 = float(high_arr[h1]), float(high_arr[h2])
            if hp2 >= hp1:  # Must have descending highs
                continue

            atr_ref = float(atr_s.iloc[l2]) if pd.notna(atr_s.iloc[l2]) else 1.0
            invalidation = hp2 + atr_ref * inval_buf
            height = hp1 - supp_level
            target = supp_level - height

            search_from = l2 + 1
            search_to = min(n, l2 + max_conf + 1)

            confirm = None
            invalidated = False
            for i in range(search_from, search_to):
                cl = close_arr[i]
                if cl > invalidation:
                    invalidated = True
                    break
                if cl < supp_level:
                    confirm = i
                    break

            if (
                invalidated
                or (confirm is None and search_to < n)
                or (confirm is None and not include_developing)
            ):
                continue

            entry_ref = float(close_arr[confirm]) if confirm is not None else supp_level
            risk = invalidation - entry_ref
            reward = entry_ref - target
            if risk <= 0 or reward <= 0 or (min_rr > 0 and (reward / risk) < min_rr):
                continue

            known_idx = int(min(max(confirm if confirm else 0, l2 + order), n - 1))
            status = "CONFIRMED" if confirm is not None else "DEVELOPING"

            points = [
                PatternPoint(l1, self._time(df.index[l1]), lp1, "SUPPORT_1"),
                PatternPoint(h1, self._time(df.index[h1]), hp1, "RESISTANCE_HIGH_1"),
                PatternPoint(l2, self._time(df.index[l2]), lp2, "SUPPORT_2"),
                PatternPoint(h2, self._time(df.index[h2]), hp2, "RESISTANCE_HIGH_2"),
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
                _seg(l1, l2, df, lp1, lp2, color="#ef4444", width=2),
                _seg(
                    h1, l2, df, hp1, supp_level, color="#f97316", width=2, dashed=True
                ),
                _seg(
                    l2,
                    min(n - 1, l2 + 10),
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
                    start_index=max(0, l1 - 2),
                    end_index=min(n - 1, l2 + 5),
                    confirmation_index=confirm,
                    points=points,
                    lines=lines,
                    neckline={"x1": l1, "y1": supp_level, "x2": l2, "y2": supp_level},
                    breakout_price=float(close_arr[confirm]) if confirm else None,
                    target=float(target),
                    invalidation=float(invalidation),
                    detected_at=self._time(df.index[known_idx]),
                    weight=self.context.weight,
                )
            )

        return results
