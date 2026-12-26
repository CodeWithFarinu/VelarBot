"""Classic Rounded Bottom / Saucer (bullish reversal) - Scalper Optimized."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..base import BasePattern
from ..models import PatternMatch, PatternPoint
from ..utils import atr, pivots, red_line


class RoundedBottom(BasePattern):
    name = "RoundedBottom"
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

        inval_buf = float(self._p("invalidation_buffer_atr", 0.3))
        min_rr = float(self._p("min_reward_risk", 0.8))
        max_conf = self.context.max_confirmation_bars

        high_arr = df["high"].to_numpy(dtype=float)
        low_arr = df["low"].to_numpy(dtype=float)
        close_arr = df["close"].to_numpy(dtype=float)

        highs = [int(h) for h in highs]
        lows = [int(l) for l in lows]

        for p1_pos in range(len(lows) - 1):
            l1 = lows[p1_pos]
            for p2_pos in range(p1_pos + 1, len(lows)):
                l2 = lows[p2_pos]
                span = l2 - l1
                if span < 15 or span > self.context.max_span * 2:
                    continue

                lp1, lp2 = float(low_arr[l1]), float(low_arr[l2])
                if abs(lp1 - lp2) / max(lp1, lp2) > 0.03:
                    continue

                mid_lows = [l for l in lows if l1 < l < l2]
                if not mid_lows:
                    continue
                bowl_low_idx = min(mid_lows, key=lambda l: low_arr[l])

                rim_level = (lp1 + lp2) / 2.0
                depth = rim_level - float(low_arr[bowl_low_idx])
                if depth <= 0:
                    continue

                atr_ref = float(atr_s.iloc[l2]) if pd.notna(atr_s.iloc[l2]) else 1.0
                invalidation = float(low_arr[bowl_low_idx]) - atr_ref * inval_buf
                target = rim_level + depth

                search_from = l2 + 1
                search_to = min(n, l2 + max_conf + 1)

                confirm = None
                invalidated = False
                for idx in range(search_from, search_to):
                    cl = close_arr[idx]
                    if cl < invalidation:
                        invalidated = True
                        break
                    if cl > rim_level:
                        confirm = idx
                        break

                if (
                    invalidated
                    or (confirm is None and search_to < n)
                    or (confirm is None and not include_developing)
                ):
                    continue

                entry_ref = (
                    float(close_arr[confirm]) if confirm is not None else rim_level
                )
                risk = entry_ref - invalidation
                reward = target - entry_ref
                if (
                    risk <= 0
                    or reward <= 0
                    or (min_rr > 0 and (reward / risk) < min_rr)
                ):
                    continue

                known_idx = int(min(max(confirm if confirm else 0, l2 + order), n - 1))
                status = "CONFIRMED" if confirm is not None else "DEVELOPING"

                points = [
                    PatternPoint(l1, self._time(df.index[l1]), lp1, "START_RIM"),
                    PatternPoint(
                        bowl_low_idx,
                        self._time(df.index[bowl_low_idx]),
                        float(low_arr[bowl_low_idx]),
                        "BOWL_BOTTOM",
                    ),
                    PatternPoint(l2, self._time(df.index[l2]), lp2, "END_RIM"),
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
                    red_line(
                        l1,
                        l2,
                        df,
                        rim_level,
                        rim_level,
                        color="#22c55e",
                        width=2,
                        dashed=True,
                    ),
                    red_line(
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
                        confidence=78,
                        start_index=max(0, l1 - 2),
                        end_index=min(n - 1, l2 + 5),
                        confirmation_index=confirm,
                        points=points,
                        lines=lines,
                        neckline={"x1": l1, "y1": rim_level, "x2": l2, "y2": rim_level},
                        breakout_price=float(close_arr[confirm]) if confirm else None,
                        target=float(target),
                        invalidation=float(invalidation),
                        detected_at=self._time(df.index[known_idx]),
                        weight=self.context.weight,
                    )
                )

        return results
