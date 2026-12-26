"""Classic Broadening Top / Megaphone (reversal) - Scalper Optimized."""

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


class BroadeningTop(BasePattern):
    name = "BroadeningTop"
    direction = "BEARISH"

    def _p(self, key: str, default):
        return getattr(self.context, key, default)

    def detect(
        self, df: pd.DataFrame, include_developing: bool = True
    ) -> list[PatternMatch]:
        df = self.validate_frame(df)
        if df.empty or len(df) < 35:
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

        if len(highs) < 2 or len(lows) < 2:
            return []

        for p1_pos in range(len(highs) - 1):
            h1 = highs[p1_pos]
            for p2_pos in range(p1_pos + 1, len(highs)):
                h2 = highs[p2_pos]
                span = h2 - h1
                if span < 10 or span > self.context.max_span:
                    continue

                hp1, hp2 = float(high_arr[h1]), float(high_arr[h2])
                if hp2 <= hp1:  # Upper line must diverge upward
                    continue

                sub_lows = [l for l in lows if h1 <= l <= h2]
                if len(sub_lows) < 2:
                    continue

                l1, l2 = sub_lows[0], sub_lows[-1]
                lp1, lp2 = float(low_arr[l1]), float(low_arr[l2])
                if lp2 >= lp1:  # Lower line must diverge downward
                    continue

                res_slope = (hp2 - hp1) / span
                supp_slope = (lp2 - lp1) / max(1, l2 - l1)

                support_at_l2 = lp2
                height = hp1 - lp1

                atr_ref = float(atr_s.iloc[l2]) if pd.notna(atr_s.iloc[l2]) else 1.0
                invalidation = hp2 + atr_ref * inval_buf
                target = support_at_l2 - height

                search_from = max(h2, l2) + 1
                search_to = min(n, search_from + max_conf)

                confirm = None
                invalidated = False
                for idx in range(search_from, search_to):
                    cl = close_arr[idx]
                    curr_supp = lp1 + supp_slope * (idx - l1)
                    if cl > invalidation:
                        invalidated = True
                        break
                    if cl < curr_supp:
                        confirm = idx
                        break

                if (
                    invalidated
                    or (confirm is None and search_to < n)
                    or (confirm is None and not include_developing)
                ):
                    continue

                entry_ref = (
                    float(close_arr[confirm]) if confirm is not None else support_at_l2
                )
                risk = invalidation - entry_ref
                reward = entry_ref - target
                if (
                    risk <= 0
                    or reward <= 0
                    or (min_rr > 0 and (reward / risk) < min_rr)
                ):
                    continue

                known_idx = int(min(max(confirm if confirm else 0, h2 + order), n - 1))
                status = "CONFIRMED" if confirm is not None else "DEVELOPING"

                points = [
                    PatternPoint(h1, self._time(df.index[h1]), hp1, "RESISTANCE_1"),
                    PatternPoint(l1, self._time(df.index[l1]), lp1, "SUPPORT_1"),
                    PatternPoint(h2, self._time(df.index[h2]), hp2, "RESISTANCE_2"),
                    PatternPoint(l2, self._time(df.index[l2]), lp2, "SUPPORT_2"),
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
                    _seg(h1, h2, df, hp1, hp2, color="#ef4444", width=2),
                    _seg(l1, l2, df, lp1, lp2, color="#22c55e", width=2),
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
                        confidence=72,
                        start_index=max(0, h1 - 2),
                        end_index=min(n - 1, h2 + 5),
                        confirmation_index=confirm,
                        points=points,
                        lines=lines,
                        neckline={"x1": l1, "y1": lp1, "x2": l2, "y2": lp2},
                        breakout_price=float(close_arr[confirm]) if confirm else None,
                        target=float(target),
                        invalidation=float(invalidation),
                        detected_at=self._time(df.index[known_idx]),
                        weight=self.context.weight,
                    )
                )

        return results
