"""Classic Bullish Flag (bullish continuation) - Scalper Optimized."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..base import BasePattern
from ..models import PatternMatch, PatternPoint
from ..utils import atr, pivots, red_line


class BullishFlag(BasePattern):
    name = "BullishFlag"
    direction = "BULLISH"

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

        for p_pos in range(len(highs) - 1):
            h1, h2 = highs[p_pos], highs[p_pos + 1]
            span = h2 - h1
            if span < 3 or span > 15:
                continue

            sub_lows = [l for l in lows if h1 < l < h2]
            if not sub_lows:
                continue
            pole_bottom_idx = min(sub_lows, key=lambda l: low_arr[l])

            hp1 = float(high_arr[h1])
            lp_bot = float(low_arr[pole_bottom_idx])
            pole_height = hp1 - lp_bot
            if pole_height <= 0:
                continue

            # Flag channel consolidation down from h1 to h2
            atr_ref = float(atr_s.iloc[h2]) if pd.notna(atr_s.iloc[h2]) else 1.0
            invalidation = lp_bot - atr_ref * inval_buf
            target = hp1 + pole_height

            search_from = h2 + 1
            search_to = min(n, h2 + max_conf + 1)

            confirm = None
            invalidated = False
            for idx in range(search_from, search_to):
                cl = close_arr[idx]
                if cl < invalidation:
                    invalidated = True
                    break
                if cl > hp1:
                    confirm = idx
                    break

            if (
                invalidated
                or (confirm is None and search_to < n)
                or (confirm is None and not include_developing)
            ):
                continue

            entry_ref = float(close_arr[confirm]) if confirm is not None else hp1
            risk = entry_ref - invalidation
            reward = target - entry_ref
            if risk <= 0 or reward <= 0 or (min_rr > 0 and (reward / risk) < min_rr):
                continue

            known_idx = int(min(max(confirm if confirm else 0, h2 + order), n - 1))
            status = "CONFIRMED" if confirm is not None else "DEVELOPING"

            points = [
                PatternPoint(
                    pole_bottom_idx,
                    self._time(df.index[pole_bottom_idx]),
                    lp_bot,
                    "POLE_BASE",
                ),
                PatternPoint(h1, self._time(df.index[h1]), hp1, "POLE_TOP_FLAG_START"),
                PatternPoint(
                    h2, self._time(df.index[h2]), float(high_arr[h2]), "FLAG_END"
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

            lines = [
                red_line(
                    pole_bottom_idx, h1, df, lp_bot, hp1, color="#22c55e", width=3
                ),
                red_line(
                    h1,
                    h2,
                    df,
                    hp1,
                    float(high_arr[h2]),
                    color="#ef4444",
                    width=2,
                    dashed=True,
                ),
                red_line(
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
                    confidence=82,
                    start_index=max(0, pole_bottom_idx - 2),
                    end_index=min(n - 1, h2 + 5),
                    confirmation_index=confirm,
                    points=points,
                    lines=lines,
                    neckline={"x1": h1, "y1": hp1, "x2": h2, "y2": hp1},
                    breakout_price=float(close_arr[confirm]) if confirm else None,
                    target=float(target),
                    invalidation=float(invalidation),
                    detected_at=self._time(df.index[known_idx]),
                    weight=self.context.weight,
                )
            )

        return results
