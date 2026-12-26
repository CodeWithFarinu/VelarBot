"""Classic Double Top (bearish reversal) - Scalper Optimized.

Detection rules (textbook + scalping tuned)
------------------------------------------
1. A realistic prior uptrend into the first peak (relaxed to 2.0 ATR for local M15/M30 structures).
2. Two swing highs at nearly the same price (percent AND ATR tolerance).
   Peaks need not be adjacent pivots; any pivot-high pair inside max_span
   is tried, provided nothing between them exceeds the peaks.
3. A real valley between them -> neckline at that swing low.
4. Second peak is not a decisive higher high (failed resistance retest).
5. CONFIRMED only when a candle *closes* below the neckline. The breakout
   bar is the FIRST such close after the second peak.
6. Target = neckline - (avg_peak - neckline).
   Invalidation = higher peak + invalidation_buffer_atr * ATR.
7. Optional reward-to-risk filter enabled with scalping flexibility.
8. Optional volume evidence: lighter volume on the second peak and heavier
   volume on the breakout add confidence.

Look-ahead awareness
--------------------
A pivot needs `order` bars after it to be recognised. `detected_at` is the
time of the first bar at which the whole pattern was actually knowable:
    DEVELOPING -> p2 + order
    CONFIRMED  -> max(confirm, p2 + order)
Use this when backtesting, and enter on the bar AFTER it.
"""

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


def _hline(i0: int, i1: int, df: pd.DataFrame, price: float, **kw) -> dict:
    return _seg(i0, i1, df, price, price, **kw)


class DoubleTop(BasePattern):
    name = "DoubleTop"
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
        if df.empty or len(df) < 30:
            return []

        order = self.context.pivot_order
        highs, lows = pivots(df, order)
        atr_s = atr(df)
        n = len(df)
        results: list[PatternMatch] = []

        tol = self.context.peak_tolerance_pct
        tol_atr = float(self._p("peak_tolerance_atr", 1.5))
        inval_buf = float(self._p("invalidation_buffer_atr", 0.3))
        min_rr = float(self._p("min_reward_risk", 0.8))
        max_conf = self.context.max_confirmation_bars

        high_arr = df["high"].to_numpy(dtype=float)
        low_arr = df["low"].to_numpy(dtype=float)
        close_arr = df["close"].to_numpy(dtype=float)

        highs = [int(h) for h in highs]
        lows = [int(l) for l in lows]

        for pos in range(len(highs) - 1):
            p1 = highs[pos]

            for pos2 in range(pos + 1, len(highs)):
                p2 = highs[pos2]
                gap = p2 - p1
                if gap > self.context.max_span:
                    break
                if gap < self.context.min_separation:
                    continue

                mid_lows = [i for i in lows if p1 < i < p2]
                if not mid_lows:
                    continue
                trough = min(mid_lows, key=lambda i: low_arr[i])

                peak1 = float(high_arr[p1])
                peak2 = float(high_arr[p2])
                neck = float(low_arr[trough])
                avg_peak = (peak1 + peak2) / 2.0
                higher = max(peak1, peak2)

                if avg_peak <= 0 or neck >= avg_peak:
                    continue

                atr_ref = atr_s.iloc[p2]
                if pd.isna(atr_ref) or atr_ref <= 0:
                    atr_ref = atr_s.iloc[trough]
                atr_ref = float(atr_ref) if pd.notna(atr_ref) else 0.0
                if atr_ref <= 0:
                    continue

                # --- peak similarity: percent AND ATR tolerance ---
                diff = abs(peak1 - peak2)
                if diff / avg_peak > tol:
                    continue
                if diff > tol_atr * atr_ref:
                    continue

                if peak2 > peak1 * (1.0 + tol * 0.75):
                    continue

                if float(high_arr[p1 : p2 + 1].max()) > higher * (1.0 + tol * 0.5):
                    continue

                # --- valley depth ---
                depth = avg_peak - neck
                depth_atr = depth / atr_ref
                if depth_atr < self.context.min_depth_atr:
                    continue

                # --- prior uptrend ---
                if not self._prior_uptrend(df, p1, atr_s):
                    continue

                # --- levels ---
                invalidation = higher + atr_ref * inval_buf
                target = neck - depth

                # --- confirmation / invalidation scan ---
                search_from = p2 + 1
                search_to = min(n, p2 + max_conf + 1)

                confirm = None
                invalidated = False
                for i in range(search_from, search_to):
                    cl = close_arr[i]
                    if cl > invalidation:
                        invalidated = True
                        break
                    if cl < neck:
                        confirm = i
                        break

                if invalidated:
                    continue

                if confirm is None and search_to < n:
                    continue
                if confirm is None and not include_developing:
                    continue

                # --- reward-to-risk check ---
                entry_ref = float(close_arr[confirm]) if confirm is not None else neck
                risk = invalidation - entry_ref
                reward = entry_ref - target
                if risk <= 0 or reward <= 0:
                    continue
                if min_rr > 0 and (reward / risk) < min_rr:
                    continue

                # --- look-ahead tracking ---
                known_idx = p2 + order
                if confirm is not None:
                    known_idx = max(confirm, known_idx)
                known_idx = int(min(known_idx, n - 1))

                status = "CONFIRMED" if confirm is not None else "DEVELOPING"
                conf = self._score(
                    df,
                    p1,
                    p2,
                    confirm,
                    peak1,
                    peak2,
                    avg_peak,
                    depth_atr,
                    tol,
                    tol_atr,
                    atr_ref,
                )

                results.append(
                    self._match(
                        df,
                        p1,
                        p2,
                        trough,
                        peak1,
                        peak2,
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

    # ------------------------------------------------------------------ #
    # filters / scoring
    # ------------------------------------------------------------------ #
    def _prior_uptrend(self, df: pd.DataFrame, p1: int, atr_s: pd.Series) -> bool:
        lookback = max(
            self.context.min_separation * 3, int(self._p("uptrend_lookback_min", 15))
        )
        start = max(0, p1 - lookback)
        if p1 - start < 8:
            return False

        window_low = df["low"].to_numpy(dtype=float)[start:p1]
        low_pos = int(np.argmin(window_low))

        rise = float(df["high"].iloc[p1]) - float(window_low[low_pos])
        atr_ref = float(atr_s.iloc[p1]) if pd.notna(atr_s.iloc[p1]) else 0.0
        if atr_ref <= 0:
            return False

        # Relaxed to 2.0 ATR for scalping responsiveness
        if rise < float(self._p("uptrend_min_atr", 2.0)) * atr_ref:
            return False

        closes = df["close"].to_numpy(dtype=float)[start : p1 + 1]
        slope = np.polyfit(np.arange(len(closes)), closes, 1)[0]
        return bool(slope > 0)

    def _volume_bonus(self, df: pd.DataFrame, p1: int, p2: int, confirm) -> float:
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
        v1, v2 = local(p1), local(p2)
        if v1 > 0 and v2 > 0 and v2 < v1:
            bonus += 5.0
        if confirm is not None:
            base = vol[max(0, confirm - 20) : confirm]
            base = base[np.isfinite(base)]
            if len(base) and vol[confirm] > float(base.mean()):
                bonus += 5.0
        return bonus

    def _score(
        self,
        df: pd.DataFrame,
        p1: int,
        p2: int,
        confirm,
        peak1: float,
        peak2: float,
        avg_peak: float,
        depth_atr: float,
        tol: float,
        tol_atr: float,
        atr_ref: float,
    ) -> int:
        diff = abs(peak1 - peak2)
        sim_pct = 1.0 - diff / (avg_peak * tol) if tol > 0 else 1.0
        sim_atr = 1.0 - diff / (tol_atr * atr_ref) if tol_atr > 0 else 1.0
        similarity = max(0.0, min(1.0, min(sim_pct, sim_atr)))

        score = (
            40
            + 25 * similarity
            + min(15.0, depth_atr * 3.0)
            + (12 if confirm is not None else 0)
            + self._volume_bonus(df, p1, p2, confirm)
        )
        return clamp_score(score)

    # ------------------------------------------------------------------ #
    # output construction
    # ------------------------------------------------------------------ #
    def _match(
        self,
        df: pd.DataFrame,
        p1: int,
        p2: int,
        trough: int,
        peak1: float,
        peak2: float,
        neck: float,
        depth: float,
        invalidation: float,
        confirm,
        status: str,
        confidence: int,
        known_idx: int,
    ) -> PatternMatch:
        end = int(confirm if confirm is not None else min(len(df) - 1, p2 + 8))
        end = max(end, p2)
        target = neck - depth
        brk = float(df["close"].iloc[confirm]) if confirm is not None else None

        points = [
            PatternPoint(p1, self._time(df.index[p1]), peak1, "LEFT_PEAK"),
            PatternPoint(trough, self._time(df.index[trough]), neck, "NECKLINE"),
            PatternPoint(p2, self._time(df.index[p2]), peak2, "RIGHT_PEAK"),
        ]
        if confirm is not None and brk is not None:
            points.append(
                PatternPoint(confirm, self._time(df.index[confirm]), brk, "BREAKOUT")
            )

        right = min(len(df) - 1, end + 3)
        left = max(0, p1 - 2)
        res = (peak1 + peak2) / 2.0

        lines = [
            _hline(p1, p2, df, res, color="#ef4444", width=3, dashed=False),
            _hline(trough, right, df, neck, color="#f97316", width=2, dashed=True),
            _hline(trough, right, df, target, color="#22c55e", width=2, dashed=True),
        ]
        if confirm is not None:
            lines.append(
                _hline(confirm, right, df, neck, color="#a78bfa", width=1, dashed=True)
            )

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
            neckline={"x1": trough, "y1": neck, "x2": right, "y2": neck},
            breakout_price=brk,
            target=float(target),
            invalidation=float(invalidation),
            detected_at=self._time(df.index[known_idx]),
            weight=self.context.weight,
        )

    @staticmethod
    def _dedupe(items: list[PatternMatch]) -> list[PatternMatch]:
        by_left: dict[int, PatternMatch] = {}
        for item in items:
            key = item.points[0].index if item.points else item.start_index
            cur = by_left.get(key)
            if cur is None or item.confidence > cur.confidence:
                by_left[key] = item

        by_confirm: dict[int, PatternMatch] = {}
        unconfirmed: list[PatternMatch] = []
        for item in by_left.values():
            if item.confirmation_index is None:
                unconfirmed.append(item)
                continue
            cur = by_confirm.get(item.confirmation_index)
            if cur is None or item.confidence > cur.confidence:
                by_confirm[item.confirmation_index] = item

        merged = list(by_confirm.values()) + unconfirmed
        return sorted(merged, key=lambda x: x.end_index)
