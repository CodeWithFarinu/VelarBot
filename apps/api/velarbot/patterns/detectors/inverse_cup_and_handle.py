"""Classic Inverse Cup and Handle (bearish continuation) - Scalper Optimized."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..base import BasePattern
from ..models import PatternMatch, PatternPoint
from ..utils import atr, pivots, red_line


class InverseCupAndHandle(BasePattern):
    name = "InverseCupAndHandle"
    direction = "BEARISH"

    def _p(self, key: str, default):
        return getattr(self.context, key, default)

    def detect(
        self, df: pd.DataFrame, include_developing: bool = True
    ) -> list[PatternMatch]:
        df = self.validate_frame(df)
        if df.empty or len(df) < 50:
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
                if abs(lp1 - lp2) / max(lp1, lp2) > 0.025:
                    continue

                cup_highs = [h for h in highs if l1 < h < l2]
                if not cup_highs:
                    continue
                cup_peak_idx = max(cup_highs, key=lambda h: high_arr[h])
                rim_level = (lp1 + lp2) / 2.0
                cup_depth = float(high_arr[cup_peak_idx]) - rim_level

                if cup_depth <= 0:
                    continue

                handle_highs = [h for h in highs if l2 < h < l2 + 20]
                if not handle_highs:
                    continue
                hh_idx = handle_highs[0]

                handle_rise = float(high_arr[hh_idx]) - rim_level
                if handle_rise <= 0 or handle_rise > cup_depth * 0.5:
                    continue

                atr_ref = float(atr_s.iloc[l2]) if pd.notna(atr_s.iloc[l2]) else 1.0
                invalidation = float(high_arr[hh_idx]) + atr_ref * inval_buf
                target = rim_level - cup_depth

                search_from = hh_idx + 1
                search_to = min(n, hh_idx + max_conf + 1)

                confirm = None
                invalidated = False
                for i in range(search_from, search_to):
                    cl = close_arr[i]
                    if cl > invalidation:
                        invalidated = True
                        break
                    if cl < rim_level:
                        confirm = i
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
                risk = invalidation - entry_ref
                reward = entry_ref - target
                if (
                    risk <= 0
                    or reward <= 0
                    or (min_rr > 0 and (reward / risk) < min_rr)
                ):
                    continue

                known_idx = int(min(max(confirm if confirm else 0, l2 + order), n - 1))
                status = "CONFIRMED" if confirm is not None else "DEVELOPING"

                points = [
                    PatternPoint(l1, self._time(df.index[l1]), lp1, "LEFT_RIM"),
                    PatternPoint(
                        cup_peak_idx,
                        self._time(df.index[cup_peak_idx]),
                        float(high_arr[cup_peak_idx]),
                        "CUP_PEAK",
                    ),
                    PatternPoint(l2, self._time(df.index[l2]), lp2, "RIGHT_RIM"),
                    PatternPoint(
                        hh_idx,
                        self._time(df.index[hh_idx]),
                        float(high_arr[hh_idx]),
                        "HANDLE_HIGH",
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

                end = int(confirm if confirm is not None else min(n - 1, hh_idx + 8))
                right_bound = min(n - 1, end + 3)

                lines = [
                    red_line(
                        l1,
                        hh_idx,
                        df,
                        rim_level,
                        rim_level,
                        color="#3b82f6",
                        width=2,
                        dashed=True,
                    ),
                    red_line(
                        hh_idx,
                        min(n - 1, hh_idx + 3),
                        df,
                        float(high_arr[hh_idx]),
                        float(close_arr[min(n - 1, hh_idx + 3)]),
                        color="#ef4444",
                        width=2,
                    ),
                    red_line(
                        l2,
                        right_bound,
                        df,
                        rim_level,
                        rim_level,
                        color="#3b82f6",
                        width=2,
                        dashed=True,
                    ),
                    red_line(
                        l2,
                        right_bound,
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
                        confidence=80,
                        start_index=max(0, l1 - 2),
                        end_index=right_bound,
                        confirmation_index=confirm,
                        points=points,
                        lines=lines,
                        neckline={
                            "x1": l1,
                            "y1": rim_level,
                            "x2": right_bound,
                            "y2": rim_level,
                        },
                        breakout_price=float(close_arr[confirm]) if confirm else None,
                        target=float(target),
                        invalidation=float(invalidation),
                        detected_at=self._time(df.index[known_idx]),
                        weight=self.context.weight,
                    )
                )

        return results
