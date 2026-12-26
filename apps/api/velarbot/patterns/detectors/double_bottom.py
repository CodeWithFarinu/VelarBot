"""Classic Double Bottom (bullish reversal) - Scalper Optimized."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..base import BasePattern
from ..models import PatternMatch, PatternPoint
from ..utils import atr, clamp_score, pivots, red_line


def _hline(i0: int, i1: int, df: pd.DataFrame, price: float, **kw) -> dict:
    return red_line(i0, i1, df, price, price, **kw)


class DoubleBottom(BasePattern):
    name = "DoubleBottom"
    direction = "BULLISH"

    def _p(self, key: str, default):
        return getattr(self.context, key, default)

    def detect(
        self, df: pd.DataFrame, include_developing: bool = True
    ) -> list[PatternMatch]:
        df = self.validate_frame(df)
        if df.empty or len(df) < 30:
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

        for pos in range(len(lows) - 1):
            t1 = lows[pos]
            for pos2 in range(pos + 1, len(lows)):
                t2 = lows[pos2]
                gap = t2 - t1
                if gap > self.context.max_span:
                    break
                if gap < self.context.min_separation:
                    continue

                mid_highs = [i for i in highs if t1 < i < t2]
                if not mid_highs:
                    continue
                peak_idx = max(mid_highs, key=lambda i: high_arr[i])

                trough1 = float(low_arr[t1])
                trough2 = float(low_arr[t2])
                neck = float(high_arr[peak_idx])
                avg_trough = (trough1 + trough2) / 2.0
                lower = min(trough1, trough2)

                if avg_trough <= 0 or neck <= avg_trough:
                    continue

                atr_ref = atr_s.iloc[t2]
                if pd.isna(atr_ref) or atr_ref <= 0:
                    atr_ref = atr_s.iloc[peak_idx]
                atr_ref = float(atr_ref) if pd.notna(atr_ref) else 0.0
                if atr_ref <= 0:
                    continue

                diff = abs(trough1 - trough2)
                if diff / avg_trough > tol or diff > tol_atr * atr_ref:
                    continue
                if trough2 < trough1 * (1.0 - tol * 0.75):
                    continue

                depth = neck - avg_trough
                depth_atr = depth / atr_ref
                if depth_atr < self.context.min_depth_atr:
                    continue

                if not self._prior_downtrend(df, t1, atr_s):
                    continue

                invalidation = lower - atr_ref * inval_buf
                target = neck + depth

                search_from = t2 + 1
                search_to = min(n, t2 + max_conf + 1)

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

                known_idx = t2 + order
                if confirm is not None:
                    known_idx = max(confirm, known_idx)
                known_idx = int(min(known_idx, n - 1))

                status = "CONFIRMED" if confirm is not None else "DEVELOPING"
                conf = clamp_score(
                    50
                    + 25 * (1.0 - diff / (avg_trough * tol))
                    + min(15.0, depth_atr * 3.0)
                    + (12 if confirm is not None else 0)
                )

                results.append(
                    self._match(
                        df,
                        t1,
                        t2,
                        peak_idx,
                        trough1,
                        trough2,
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
        peak_idx,
        trough1,
        trough2,
        neck,
        depth,
        invalidation,
        confirm,
        status,
        confidence,
        known_idx,
    ) -> PatternMatch:
        end = int(confirm if confirm is not None else min(len(df) - 1, t2 + 8))
        end = max(end, t2)
        target = neck + depth
        brk = float(df["close"].iloc[confirm]) if confirm is not None else None

        points = [
            PatternPoint(t1, self._time(df.index[t1]), trough1, "LEFT_TROUGH"),
            PatternPoint(peak_idx, self._time(df.index[peak_idx]), neck, "NECKLINE"),
            PatternPoint(t2, self._time(df.index[t2]), trough2, "RIGHT_TROUGH"),
        ]
        if confirm is not None and brk is not None:
            points.append(
                PatternPoint(confirm, self._time(df.index[confirm]), brk, "BREAKOUT")
            )

        right = min(len(df) - 1, end + 3)
        left = max(0, t1 - 2)

        lines = [
            red_line(t1, peak_idx, df, trough1, neck),
            red_line(peak_idx, t2, df, neck, trough2),
            _hline(peak_idx, right, df, neck, dashed=True),
            _hline(peak_idx, right, df, target, dashed=True),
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
            neckline={"x1": peak_idx, "y1": neck, "x2": right, "y2": neck},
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
