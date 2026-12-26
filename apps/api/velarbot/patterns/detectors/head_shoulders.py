"""Classic Head and Shoulders (bearish reversal) - Scalper Optimized.

Detection rules (textbook + scalping tuned)
------------------------------------------
1. A realistic prior uptrend into the pattern (size, duration, and slope checked).
2. Three successive peaks (Left Shoulder, Head, Right Shoulder) where the Head
   strictly exceeds both shoulders, and shoulders are symmetric within tolerance.
3. Two distinct valley troughs establishing a sloped or horizontal neckline.
4. CONFIRMED only when a candle *closes* below the projected neckline. The breakout
   bar is the FIRST such close after the right shoulder.
5. Target = neckline_end - (head_height).
   Invalidation = max(head, right_shoulder) + invalidation_buffer_atr * ATR.
6. Optional reward-to-risk filter: ensures the measured move justifies the stop distance.
7. Optional volume evidence: peak volume declining from left shoulder to right,
   with a volume surge on the neckline breakout.

Look-ahead awareness
--------------------
A pivot needs `order` bars after it to be recognized. `detected_at` is the
time of the first bar at which the whole pattern was actually knowable:
    DEVELOPING -> right + order
    CONFIRMED  -> max(confirm, right + order)
Use this when backtesting, and enter on the bar AFTER it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..base import BasePattern
from ..models import PatternMatch, PatternPoint
from ..utils import atr, clamp_score, line_value, pivots, red_line


class HeadAndShoulders(BasePattern):
    name = "HeadAndShoulders"
    direction = "BEARISH"

    # ------------------------------------------------------------------ #
    # parameter helpers
    # ------------------------------------------------------------------ #
    def _p(self, key: str, default):
        return getattr(self.context, key, default)

    # ------------------------------------------------------------------ #
    # detection
    # ------------------------------------------------------------------ #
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

        shoulder_tol_pct = float(self._p("shoulder_tolerance_pct", 0.03))
        tol_atr = float(self._p("shoulder_tolerance_atr", 1.5))
        inval_buf = float(self._p("invalidation_buffer_atr", 0.3))
        min_rr = float(self._p("min_reward_risk", 0.8))
        max_conf = self.context.max_confirmation_bars

        high_arr = df["high"].to_numpy(dtype=float)
        low_arr = df["low"].to_numpy(dtype=float)
        close_arr = df["close"].to_numpy(dtype=float)

        highs = [int(h) for h in highs]
        lows = [int(l) for l in lows]

        # Iterate through pivot triples for Left Shoulder, Head, Right Shoulder
        for j in range(1, len(highs) - 1):
            left, head, right = highs[j - 1], highs[j], highs[j + 1]
            if not (left < head < right):
                continue

            span = right - left
            if span < self.context.min_separation * 2 or span > self.context.max_span:
                continue

            # Find valley troughs between shoulders and head
            between1 = [i for i in lows if left < i < head]
            between2 = [i for i in lows if head < i < right]
            if not between1 or not between2:
                continue

            ltrough = min(between1, key=lambda i: low_arr[i])
            rtrough = min(between2, key=lambda i: low_arr[i])
            if ltrough >= rtrough:
                continue

            ls = float(high_arr[left])
            hd = float(high_arr[head])
            rs = float(high_arr[right])
            nl1 = float(low_arr[ltrough])
            nl2 = float(low_arr[rtrough])

            # Head must be higher than both shoulders
            if hd <= ls or hd <= rs:
                continue

            # Single, consistent ATR reference anchored at the right shoulder/head
            atr_ref = atr_s.iloc[right]
            if pd.isna(atr_ref) or atr_ref <= 0:
                atr_ref = atr_s.iloc[head]
            atr_ref = float(atr_ref) if pd.notna(atr_ref) else 0.0
            if atr_ref <= 0:
                continue

            # Shoulder similarity (Percent AND ATR tolerance)
            avg_shoulder = (ls + rs) / 2.0
            diff = abs(ls - rs)
            shoulder_similarity_pct = 1.0 - (diff / max(avg_shoulder, 1e-12))
            if (
                shoulder_similarity_pct < (1.0 - shoulder_tol_pct)
                or diff > tol_atr * atr_ref
            ):
                continue

            # Head prominence & valley depth
            neckline_at_head = line_value(ltrough, nl1, rtrough, nl2, head)
            head_prominence = hd - neckline_at_head
            depth_atr = head_prominence / atr_ref
            if head_prominence <= 0 or depth_atr < self.context.min_depth_atr:
                continue

            # Prior uptrend check into Left Shoulder
            if not self._prior_uptrend(df, left, atr_s):
                continue

            # --- levels ---
            invalidation = max(hd, rs) + atr_ref * inval_buf

            # --- confirmation / invalidation scan ---
            search_from = right + 1
            search_to = min(n, right + max_conf + 1)

            confirm = None
            invalidated = False
            for i in range(search_from, search_to):
                cl = close_arr[i]
                nl_i = line_value(ltrough, nl1, rtrough, nl2, i)
                if cl > invalidation:
                    invalidated = True
                    break
                if cl < nl_i:
                    confirm = i
                    break

            if invalidated:
                continue

            if confirm is None and search_to < n:
                continue
            if confirm is None and not include_developing:
                continue

            # --- reward-to-risk check ---
            end = int(confirm if confirm is not None else min(n - 1, right + 8))
            end = max(end, right)
            nl_end = line_value(ltrough, nl1, rtrough, nl2, end)
            height = hd - neckline_at_head
            target = nl_end - height

            entry_ref = float(close_arr[confirm]) if confirm is not None else nl_end
            risk = invalidation - entry_ref
            reward = entry_ref - target
            if risk <= 0 or reward <= 0:
                continue
            if min_rr > 0 and (reward / risk) < min_rr:
                continue

            # --- look-ahead tracking (no look-ahead bias) ---
            known_idx = right + order
            if confirm is not None:
                known_idx = max(confirm, known_idx)
            known_idx = int(min(known_idx, n - 1))

            status = "CONFIRMED" if confirm is not None else "DEVELOPING"
            breakout = float(close_arr[confirm]) if confirm is not None else None

            confidence = self._score(
                df, left, head, right, confirm, shoulder_similarity_pct, depth_atr
            )

            points = [
                PatternPoint(left, self._time(df.index[left]), ls, "LEFT_SHOULDER"),
                PatternPoint(
                    ltrough, self._time(df.index[ltrough]), nl1, "LEFT_NECKLINE"
                ),
                PatternPoint(head, self._time(df.index[head]), hd, "HEAD"),
                PatternPoint(
                    rtrough, self._time(df.index[rtrough]), nl2, "RIGHT_NECKLINE"
                ),
                PatternPoint(right, self._time(df.index[right]), rs, "RIGHT_SHOULDER"),
            ]
            if confirm is not None and breakout is not None:
                points.append(
                    PatternPoint(
                        confirm, self._time(df.index[confirm]), breakout, "BREAKOUT"
                    )
                )

            right_bound = min(n - 1, end + 3)
            left_bound = max(0, left - 2)

            lines = [
                red_line(left, ltrough, df, ls, nl1),
                red_line(ltrough, head, df, nl1, hd),
                red_line(head, rtrough, df, hd, nl2),
                red_line(rtrough, right, df, nl2, rs),
                red_line(
                    ltrough,
                    right_bound,
                    df,
                    nl1,
                    line_value(ltrough, nl1, rtrough, nl2, right_bound),
                    dashed=True,
                ),
            ]

            results.append(
                PatternMatch(
                    pattern=self.name,
                    direction=self.direction,
                    status=status,
                    confidence=confidence,
                    start_index=left_bound,
                    end_index=right_bound,
                    confirmation_index=confirm,
                    points=points,
                    lines=lines,
                    neckline={
                        "x1": ltrough,
                        "y1": nl1,
                        "x2": right_bound,
                        "y2": line_value(ltrough, nl1, rtrough, nl2, right_bound),
                    },
                    breakout_price=breakout,
                    target=float(target),
                    invalidation=float(invalidation),
                    detected_at=self._time(df.index[known_idx]),
                    weight=self.context.weight,
                )
            )

        return sorted(results, key=lambda x: x.end_index)

    # ------------------------------------------------------------------ #
    # filters / scoring
    # ------------------------------------------------------------------ #
    def _prior_uptrend(self, df: pd.DataFrame, left: int, atr_s: pd.Series) -> bool:
        lookback = max(
            self.context.min_separation * 3, int(self._p("uptrend_lookback_min", 20))
        )
        start = max(0, left - lookback)
        if left - start < 8:
            return False

        window_low = df["low"].to_numpy(dtype=float)[start:left]
        low_pos = int(np.argmin(window_low))

        rise = float(df["high"].iloc[left]) - float(window_low[low_pos])
        atr_ref = float(atr_s.iloc[left]) if pd.notna(atr_s.iloc[left]) else 0.0
        if atr_ref <= 0:
            return False

        if rise < float(self._p("uptrend_min_atr", 2.5)) * atr_ref:
            return False

        closes = df["close"].to_numpy(dtype=float)[start : left + 1]
        slope = np.polyfit(np.arange(len(closes)), closes, 1)[0]
        return bool(slope > 0)

    def _volume_bonus(self, df: pd.DataFrame, left: int, right: int, confirm) -> float:
        if not self._p("use_volume", True) or "volume" not in df.columns:
            return 0.0
        vol = pd.to_numeric(df["volume"], errors="coerce").to_numpy(dtype=float)
        if not np.isfinite(vol).any() or np.nanmax(vol) <= 0:
            return 0.0

        def local(i: int) -> float:
            seg = vol[max(0, i - 2) : i + 3]
            seg = seg[np.isfinite(seg)]
            return float(seg.mean()) if len(seg) else 0.0

        bonus = 0.0
        v_left, v_right = local(left), local(right)
        if v_left > 0 and v_right > 0 and v_right < v_left:
            bonus += 5.0  # Declining volume into right shoulder
        if confirm is not None:
            base = vol[max(0, confirm - 20) : confirm]
            base = base[np.isfinite(base)]
            if len(base) and vol[confirm] > float(base.mean()):
                bonus += 5.0  # Volume surge on breakout
        return bonus

    def _score(
        self,
        df: pd.DataFrame,
        left: int,
        head: int,
        right: int,
        confirm,
        shoulder_similarity: float,
        depth_atr: float,
    ) -> int:
        score = (
            45
            + 30 * shoulder_similarity
            + min(15.0, depth_atr * 3.0)
            + (10 if confirm is not None else 0)
            + self._volume_bonus(df, left, right, confirm)
        )
        return clamp_score(score)
