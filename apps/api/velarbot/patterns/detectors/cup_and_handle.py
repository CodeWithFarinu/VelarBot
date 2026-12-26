"""Classic Cup and Handle (bullish continuation) - Scalper Optimized with Curved U-Cup."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..base import BasePattern
from ..models import PatternMatch, PatternPoint
from ..utils import atr, clamp_score, pivots, red_line


def _hline(i0: int, i1: int, df: pd.DataFrame, price: float, **kw) -> dict:
    return red_line(i0, i1, df, price, price, **kw)


class CupAndHandle(BasePattern):
    name = "CupAndHandle"
    direction = "BULLISH"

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

        for p1_pos in range(len(highs) - 1):
            h1 = highs[p1_pos]
            for p2_pos in range(p1_pos + 1, len(highs)):
                h2 = highs[p2_pos]
                span = h2 - h1
                if span < 15 or span > self.context.max_span * 2:
                    continue

                hp1, hp2 = float(high_arr[h1]), float(high_arr[h2])
                if abs(hp1 - hp2) / max(hp1, hp2) > 0.025:
                    continue

                cup_lows = [l for l in lows if h1 < l < h2]
                if not cup_lows:
                    continue
                cup_bottom_idx = min(cup_lows, key=lambda l: low_arr[l])
                cup_depth = ((hp1 + hp2) / 2.0) - float(low_arr[cup_bottom_idx])

                if cup_depth <= 0:
                    continue

                handle_lows = [l for l in lows if h2 < l < l + 20]
                if not handle_lows:
                    continue
                hl_idx = handle_lows[0]

                rim_level = (hp1 + hp2) / 2.0
                handle_drop = rim_level - float(low_arr[hl_idx])
                if handle_drop <= 0 or handle_drop > cup_depth * 0.5:
                    continue

                atr_ref = float(atr_s.iloc[h2]) if pd.notna(atr_s.iloc[h2]) else 1.0
                invalidation = float(low_arr[hl_idx]) - atr_ref * inval_buf
                target = rim_level + cup_depth

                search_from = hl_idx + 1
                search_to = min(n, hl_idx + max_conf + 1)

                confirm = None
                invalidated = False
                for i in range(search_from, search_to):
                    cl = close_arr[i]
                    if cl < invalidation:
                        invalidated = True
                        break
                    if cl > rim_level:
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
                risk = entry_ref - invalidation
                reward = target - entry_ref
                if (
                    risk <= 0
                    or reward <= 0
                    or (min_rr > 0 and (reward / risk) < min_rr)
                ):
                    continue

                known_idx = int(min(max(confirm if confirm else 0, h2 + order), n - 1))
                status = "CONFIRMED" if confirm is not None else "DEVELOPING"

                points = [
                    PatternPoint(h1, self._time(df.index[h1]), hp1, "LEFT_RIM"),
                    PatternPoint(
                        cup_bottom_idx,
                        self._time(df.index[cup_bottom_idx]),
                        float(low_arr[cup_bottom_idx]),
                        "CUP_BOTTOM",
                    ),
                    PatternPoint(h2, self._time(df.index[h2]), hp2, "RIGHT_RIM"),
                    PatternPoint(
                        hl_idx,
                        self._time(df.index[hl_idx]),
                        float(low_arr[hl_idx]),
                        "HANDLE_LOW",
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

                end = int(confirm if confirm is not None else min(n - 1, hl_idx + 8))
                right_bound = min(n - 1, end + 3)

                # Generate smooth curved U-shape multi-segments for the cup base
                curved_lines = []
                x_pts = np.linspace(h1, h2, 7).astype(int)
                # Parabolic curve interpolation formula for the U-shape
                for k in range(len(x_pts) - 1):
                    xa, xb = int(x_pts[k]), int(x_pts[k + 1])
                    # Quadratic interpolation bowing downward toward cup_bottom_idx
                    fa = rim_level - cup_depth * (
                        1.0 - ((xa - cup_bottom_idx) / max(1, h2 - h1)) ** 2
                    )
                    fb = rim_level - cup_depth * (
                        1.0 - ((xb - cup_bottom_idx) / max(1, h2 - h1)) ** 2
                    )
                    # Clamp prices visually to realistic candle bounds
                    fa = max(float(low_arr[cup_bottom_idx]), min(rim_level, fa))
                    fb = max(float(low_arr[cup_bottom_idx]), min(rim_level, fb))
                    curved_lines.append(red_line(xa, xb, df, fa, fb))

                lines = curved_lines + [
                    red_line(h2, hl_idx, df, hp2, float(low_arr[hl_idx])),
                    red_line(
                        hl_idx,
                        min(n - 1, hl_idx + 3),
                        df,
                        float(low_arr[hl_idx]),
                        float(close_arr[min(n - 1, hl_idx + 3)]),
                    ),
                    _hline(h1, right_bound, df, rim_level, dashed=True),
                    _hline(h2, right_bound, df, target, dashed=True),
                ]

                results.append(
                    PatternMatch(
                        pattern=self.name,
                        direction=self.direction,
                        status=status,
                        confidence=80,
                        start_index=max(0, h1 - 2),
                        end_index=right_bound,
                        confirmation_index=confirm,
                        points=points,
                        lines=lines,
                        neckline={
                            "x1": h1,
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
