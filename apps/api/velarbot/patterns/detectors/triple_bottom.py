"""Classic Triple Bottom (bullish reversal) - Scalper Optimized."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..base import BasePattern
from ..models import PatternMatch, PatternPoint
from ..utils import atr, clamp_score, pivots, red_line


def _hline(i0: int, i1: int, df: pd.DataFrame, price: float, **kw) -> dict:
    return red_line(i0, i1, df, price, price, **kw)


class TripleBottom(BasePattern):
    name = "TripleBottom"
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

        tol = self.context.peak_tolerance_pct
        tol_atr = float(self._p("trough_tolerance_atr", 1.5))
        inval_buf = float(self._p("invalidation_buffer_atr", 0.3))
        min_rr = float(self._p("min_reward_risk", 0.8))
        max_conf = self.context.max_confirmation_bars

        high_arr = df["high"].to_numpy(dtype=float)
        low_arr = df["low"].to_numpy(dtype=float)
        close_arr = df["close"].to_numpy(dtype=float)

        highs = [int(h) for h in highs]
        lows = [int(l) for l in lows]

        for pos in range(len(lows) - 2):
            t1, t2, t3 = lows[pos], lows[pos + 1], lows[pos + 2]
            if not (t1 < t2 < t3):
                continue
            if (t3 - t1) > self.context.max_span * 1.5 or (
                t3 - t1
            ) < self.context.min_separation * 2:
                continue

            between1 = [i for i in highs if t1 < i < t2]
            between2 = [i for i in highs if t2 < i < t3]
            if not between1 or not between2:
                continue

            p1 = max(between1, key=lambda i: high_arr[i])
            p2 = max(between2, key=lambda i: high_arr[i])

            trough1, trough2, trough3 = (
                float(low_arr[t1]),
                float(low_arr[t2]),
                float(low_arr[t3]),
            )
            neck1, neck2 = float(high_arr[p1]), float(high_arr[p2])
            neck = max(neck1, neck2)

            avg_trough = (trough1 + trough2 + trough3) / 3.0
            lower = min(trough1, trough2, trough3)

            if avg_trough <= 0 or neck <= avg_trough:
                continue

            atr_ref = atr_s.iloc[t3]
            if pd.isna(atr_ref) or atr_ref <= 0:
                atr_ref = atr_s.iloc[t2]
            atr_ref = float(atr_ref) if pd.notna(atr_ref) else 0.0
            if atr_ref <= 0:
                continue

            if (
                abs(trough1 - trough2) / avg_trough > tol
                or abs(trough2 - trough3) / avg_trough > tol
            ):
                continue

            depth = neck - avg_trough
            depth_atr = depth / atr_ref
            if depth_atr < self.context.min_depth_atr:
                continue

            if not self._prior_downtrend(df, t1, atr_s):
                continue

            invalidation = lower - atr_ref * inval_buf
            target = neck + depth

            search_from = t3 + 1
            search_to = min(n, t3 + max_conf + 1)

            confirm = None
            invalidated = False
            for i in range(search_from, search_to):
                cl = close_arr[i]
                if cl < invalidation:
                    invalidated = True
                    break
                if cl > neck:
                    confirm = i
                    break

            if invalidated:
                continue
            if confirm is None and search_to < n:
                continue
            if confirm is None and not include_developing:
                continue

            entry_ref = float(close_arr[confirm]) if confirm is not None else neck
            risk = entry_ref - invalidation
            reward = target - entry_ref
            if risk <= 0 or reward <= 0:
                continue
            if min_rr > 0 and (reward / risk) < min_rr:
                continue

            known_idx = t3 + order
            if confirm is not None:
                known_idx = max(confirm, known_idx)
            known_idx = int(min(known_idx, n - 1))

            status = "CONFIRMED" if confirm is not None else "DEVELOPING"
            conf = clamp_score(
                55 + min(15.0, depth_atr * 3.0) + (12 if confirm is not None else 0)
            )

            results.append(
                self._match(
                    df,
                    t1,
                    t2,
                    t3,
                    p1,
                    p2,
                    trough1,
                    trough2,
                    trough3,
                    neck,
                    depth,
                    invalidation,
                    confirm,
                    status,
                    conf,
                    known_idx,
                )
            )

        return self._dedupe(results)

    def _prior_downtrend(self, df: pd.DataFrame, t1: int, atr_s: pd.Series) -> bool:
        lookback = max(self.context.min_separation * 3, 15)
        start = max(0, t1 - lookback)
        if t1 - start < 8:
            return False
        window_high = df["high"].to_numpy(dtype=float)[start:t1]
        drop = float(window_high.max()) - float(df["low"].iloc[t1])
        atr_ref = float(atr_s.iloc[t1]) if pd.notna(atr_s.iloc[t1]) else 0.0
        if atr_ref <= 0:
            return False
        return drop >= float(self._p("downtrend_min_atr", 2.0)) * atr_ref

    def _match(
        self,
        df,
        t1,
        t2,
        t3,
        p1,
        p2,
        trough1,
        trough2,
        trough3,
        neck,
        depth,
        invalidation,
        confirm,
        status,
        confidence,
        known_idx,
    ) -> PatternMatch:
        end = int(confirm if confirm is not None else min(len(df) - 1, t3 + 8))
        end = max(end, t3)
        target = neck + depth
        brk = float(df["close"].iloc[confirm]) if confirm is not None else None

        points = [
            PatternPoint(t1, self._time(df.index[t1]), trough1, "TROUGH_1"),
            PatternPoint(
                p1, self._time(df.index[p1]), float(df["high"].iloc[p1]), "PEAK_1"
            ),
            PatternPoint(t2, self._time(df.index[t2]), trough2, "TROUGH_2"),
            PatternPoint(
                p2, self._time(df.index[p2]), float(df["high"].iloc[p2]), "PEAK_2"
            ),
            PatternPoint(t3, self._time(df.index[t3]), trough3, "TROUGH_3"),
        ]
        if confirm is not None and brk is not None:
            points.append(
                PatternPoint(confirm, self._time(df.index[confirm]), brk, "BREAKOUT")
            )

        right = min(len(df) - 1, end + 3)
        left = max(0, t1 - 2)

        lines = [
            red_line(t1, p1, df, trough1, float(df["high"].iloc[p1])),
            red_line(p1, t2, df, float(df["high"].iloc[p1]), trough2),
            red_line(t2, p2, df, trough2, float(df["high"].iloc[p2])),
            red_line(p2, t3, df, float(df["high"].iloc[p2]), trough3),
            _hline(p1, right, df, neck, dashed=True),
            _hline(p1, right, df, target, dashed=True),
        ]
        return PatternMatch(
            pattern=self.name,
            direction=self.direction,
            status=status,
            confidence=confidence,
            start_index=left,
            end_index=right,
            confirmation_index=confirm,
            points=points,
            lines=lines,
            neckline={"x1": p1, "y1": neck, "x2": right, "y2": neck},
            breakout_price=brk,
            target=float(target),
            invalidation=float(invalidation),
            detected_at=self._time(df.index[known_idx]),
            weight=self.context.weight,
        )

    @staticmethod
    def _dedupe(items: list[PatternMatch]) -> list[PatternMatch]:
        best = {}
        for item in items:
            key = item.points[0].index if item.points else item.start_index
            if key not in best or item.confidence > best[key].confidence:
                best[key] = item
        return sorted(best.values(), key=lambda x: x.end_index)
