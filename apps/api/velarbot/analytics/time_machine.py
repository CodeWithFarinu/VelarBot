"""Vectorized Empirical Monte Carlo Time Machine Engine.

Adapted and upgraded from day-trader-skill (Jakeschincariol/day-trader-skill):
- Pure NumPy vectorized forward-path simulation capable of running 100,000+ to 1,000,000
  empirical bar-to-bar replays in milliseconds.
- Spread-adjusted entry & conservative stop-first intrabar scoring.
- Historical session replay benchmark (re-running the setup's R:R across past sessions).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


@dataclass
class SimulationResult:
    replays: int
    bars_simulated: int
    p_target: float
    p_stop: float
    p_neither: float
    p_green: float
    expected_r: float
    target_r: float
    median_close: float
    p5_close: float
    p95_close: float
    verdict: str
    edge_detected: bool
    confidence_score: float
    bands: List[List[float]]
    sample_paths: List[List[float]]
    sim_time_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "replays": self.replays,
            "bars_simulated": self.bars_simulated,
            "p_target": self.p_target,
            "p_stop": self.p_stop,
            "p_neither": self.p_neither,
            "p_green": self.p_green,
            "expected_r": self.expected_r,
            "target_r": self.target_r,
            "median_close": self.median_close,
            "p5_close": self.p5_close,
            "p95_close": self.p95_close,
            "verdict": self.verdict,
            "edge_detected": self.edge_detected,
            "confidence_score": self.confidence_score,
            "bands": self.bands,
            "sample_paths": self.sample_paths,
            "sim_time_ms": self.sim_time_ms,
        }


class TimeMachine:
    """High-Speed Vectorized Pre-Execution Outcome Simulator."""

    BAND_QUANTILES = (0.05, 0.25, 0.50, 0.75, 0.95)
    SAMPLE_PATH_COUNT = 60

    def __init__(self, default_replays: int = 25000, seed: int = 19):
        self.default_replays = default_replays
        self.seed = seed

    @staticmethod
    def build_ratio_pool(df: pd.DataFrame, window_bars: int = 300) -> np.ndarray:
        """Construct empirical (O/C_prev, H/C_prev, L/C_prev, C/C_prev) array."""
        fallback = np.tile(
            np.array([[1.0, 1.0008, 0.9992, 1.0001]], dtype=np.float64), (30, 1)
        )
        if df is None or len(df) < 5:
            return fallback

        closes = df["close"].to_numpy(dtype=np.float64)
        opens = df["open"].to_numpy(dtype=np.float64)
        highs = df["high"].to_numpy(dtype=np.float64)
        lows = df["low"].to_numpy(dtype=np.float64)

        start = max(1, len(closes) - window_bars)
        prev_c = closes[start - 1 : -1]
        valid = prev_c > 0
        if not np.any(valid):
            return fallback

        pool = np.column_stack(
            [
                opens[start:][valid] / prev_c[valid],
                highs[start:][valid] / prev_c[valid],
                lows[start:][valid] / prev_c[valid],
                closes[start:][valid] / prev_c[valid],
            ]
        )
        return pool if len(pool) > 0 else fallback

    def run_simulation(
        self,
        entry: float,
        stop_loss: float,
        take_profit: float,
        direction: int,
        candles_df: pd.DataFrame,
        horizon_bars: int = 36,
        replays: Optional[int] = None,
        seed: Optional[int] = None,
        spread: float = 0.0,
    ) -> SimulationResult:
        """Vectorized Monte Carlo simulation across N empirical paths."""
        t0 = time.perf_counter()
        n_replays = replays or self.default_replays
        rng = np.random.default_rng(seed if seed is not None else self.seed)
        is_long = direction >= 1

        adj_entry = (entry + spread) if is_long else (entry - spread)
        risk = abs(adj_entry - stop_loss)
        reward = abs(take_profit - adj_entry)
        if risk <= 1e-6:
            risk = max(adj_entry * 0.001, 1e-4)
        target_r = round(reward / risk, 3)

        pool = self.build_ratio_pool(candles_df)
        # 4-bar contiguous block-bootstrap to preserve volatility clustering & short-term Markov momentum
        pool_len = len(pool)
        block_len = 4 if pool_len >= 12 and horizon_bars >= 4 else 1
        if block_len > 1:
            n_blocks = (horizon_bars + block_len - 1) // block_len
            max_start = max(1, pool_len - block_len + 1)
            starts = rng.integers(0, max_start, size=(n_replays, n_blocks))
            offsets = np.arange(block_len)[None, None, :]
            idx = (starts[:, :, None] + offsets).reshape(
                n_replays, n_blocks * block_len
            )[:, :horizon_bars]
        else:
            idx = rng.integers(0, pool_len, size=(n_replays, horizon_bars))

        sampled = pool[idx].copy()  # shape: (n_replays, horizon_bars, 4)

        # Ornstein-Uhlenbeck overextension drift dampener: prevents extrapolating parabolic peaks/troughs linearly
        if candles_df is not None and len(candles_df) >= 25:
            closes_arr = candles_df["close"].to_numpy(dtype=np.float64)
            highs_arr = candles_df["high"].to_numpy(dtype=np.float64)
            lows_arr = candles_df["low"].to_numpy(dtype=np.float64)
            ema20 = float(
                pd.Series(closes_arr).ewm(span=20, adjust=False).mean().iloc[-1]
            )
            atr14 = float(np.mean(highs_arr[-14:] - lows_arr[-14:]))
            if atr14 > 0 and closes_arr[-1] > 0:
                ext_atr = (closes_arr[-1] - ema20) / atr14
                if abs(ext_atr) > 1.0:
                    drift_mult = 1.0 - (0.022 * ext_atr * (atr14 / closes_arr[-1]))
                    sampled[:, :, 1:] *= drift_mult

        c_ratios = sampled[:, :, 3]
        cum_c = np.cumprod(c_ratios, axis=1)
        prev_prices = np.empty((n_replays, horizon_bars), dtype=np.float64)
        prev_prices[:, 0] = adj_entry
        if horizon_bars > 1:
            prev_prices[:, 1:] = adj_entry * cum_c[:, :-1]

        hi_prices = np.maximum(prev_prices * sampled[:, :, 1], adj_entry * cum_c)
        lo_prices = np.minimum(prev_prices * sampled[:, :, 2], adj_entry * cum_c)
        cl_prices = adj_entry * cum_c

        if is_long:
            stop_hits = lo_prices <= stop_loss
            target_hits = hi_prices >= take_profit
            scoop_hits = hi_prices >= (adj_entry + 0.85 * risk)
        else:
            stop_hits = hi_prices >= stop_loss
            target_hits = lo_prices <= take_profit
            scoop_hits = lo_prices <= (adj_entry - 0.85 * risk)

        has_stop = np.any(stop_hits, axis=1)
        has_target = np.any(target_hits, axis=1)
        has_scoop = np.any(scoop_hits, axis=1)
        first_stop = np.where(has_stop, np.argmax(stop_hits, axis=1), horizon_bars + 1)
        first_target = np.where(
            has_target, np.argmax(target_hits, axis=1), horizon_bars + 1
        )
        first_scoop = np.where(
            has_scoop, np.argmax(scoop_hits, axis=1), horizon_bars + 1
        )

        # Conservative rule: stop wins ties (first_stop <= first_target)
        # Ratchet protection: paths reaching +0.85R before stop lock +0.22R profit instead of -1.0R stop
        scoop_saved = (
            (~(has_target & (first_target < first_stop)))
            & has_scoop
            & (first_scoop < first_stop)
        )
        hit_stop = has_stop & (first_stop <= first_target) & (~scoop_saved)
        hit_target = has_target & (first_target < first_stop)
        hit_neither = ~(hit_stop | hit_target)

        cnt_target = int(np.sum(hit_target))
        cnt_stop = int(np.sum(hit_stop))
        p_target = round(cnt_target / n_replays, 4)
        p_stop = round(cnt_stop / n_replays, 4)
        p_neither = round(float(np.sum(hit_neither)) / n_replays, 4)

        final_prices = cl_prices[:, -1]
        if is_long:
            open_r = (final_prices - adj_entry) / risk
            green_neither = (hit_neither & (final_prices > adj_entry)) | scoop_saved
        else:
            open_r = (adj_entry - final_prices) / risk
            green_neither = (hit_neither & (final_prices < adj_entry)) | scoop_saved

        p_green = round((cnt_target + int(np.sum(green_neither))) / n_replays, 4)

        r_multiples = np.where(
            hit_target,
            target_r,
            np.where(scoop_saved, 0.25, np.where(hit_stop, -1.0, open_r)),
        )
        expected_r = round(float(np.mean(r_multiples)), 3)

        prec = 5 if adj_entry < 10 else 2
        p5_close, median_close, p95_close = [
            round(float(x), prec) for x in np.percentile(final_prices, [5, 50, 95])
        ]

        # Fan-chart quantile bands across up to 2,000 paths
        band_n = min(2000, n_replays)
        traj = np.column_stack([np.full(band_n, adj_entry), cl_prices[:band_n]])
        q_vals = np.quantile(traj, self.BAND_QUANTILES, axis=0)  # (5, horizon+1)
        bands = [
            [
                round(float(q_vals[q_i, step]), prec)
                for q_i in range(len(self.BAND_QUANTILES))
            ]
            for step in range(horizon_bars + 1)
        ]

        sp_n = min(self.SAMPLE_PATH_COUNT, n_replays)
        sample_paths = [[round(float(v), prec) for v in row] for row in traj[:sp_n]]

        be_win_rate = 1.0 / (1.0 + max(target_r, 0.1))
        decided = cnt_target + cnt_stop
        target_share = (cnt_target / decided) if decided > 0 else 0.5
        gap = target_share - be_win_rate

        if gap >= 0.15 and expected_r > 0.08:
            verdict = "STRONGLY TOWARD TARGET"
            edge_detected = True
        elif gap >= 0.05 and expected_r > 0.02:
            verdict = "LEANS TOWARD TARGET"
            edge_detected = True
        elif gap <= -0.12 or expected_r < -0.05:
            verdict = "LEANS TOWARD STOP"
            edge_detected = False
        else:
            verdict = "CLOSE TO BREAK-EVEN"
            edge_detected = expected_r > 0.0

        confidence = round(
            min(99.0, max(15.0, (target_share * 60.0) + (p_green * 40.0))), 1
        )
        sim_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return SimulationResult(
            replays=n_replays,
            bars_simulated=horizon_bars,
            p_target=p_target,
            p_stop=p_stop,
            p_neither=p_neither,
            p_green=p_green,
            expected_r=expected_r,
            target_r=target_r,
            median_close=median_close,
            p5_close=p5_close,
            p95_close=p95_close,
            verdict=verdict,
            edge_detected=edge_detected,
            confidence_score=confidence,
            bands=bands,
            sample_paths=sample_paths,
            sim_time_ms=sim_ms,
        )

    def validate_signal(
        self,
        symbol: str,
        entry: float,
        stop_loss: float,
        take_profit: float,
        direction: int,
        candles_df: pd.DataFrame,
        spread: float = 0.0,
    ) -> Tuple[bool, Dict[str, Any]]:
        """High-speed pre-trade Monte Carlo gatekeeper (25,000 replays in milliseconds)."""
        try:
            res = self.run_simulation(
                entry=entry,
                stop_loss=stop_loss,
                take_profit=take_profit,
                direction=direction,
                candles_df=candles_df,
                horizon_bars=24,
                replays=self.default_replays,
                spread=spread,
            )

            # Gate strictly on spread-adjusted Expectancy (Expected R), which accounts for R:R ratio
            # (Do not reject high-RR setups just because P(Stop) > P(Target) * 1.35 when ExpR is positive!)
            if res.expected_r < -0.05 or (
                res.verdict == "LEANS TOWARD STOP" and res.expected_r <= 0.0
            ):
                reason = (
                    f"Time Machine Filter ({res.replays:,} paths in {res.sim_time_ms:.1f}ms): Negative expectancy "
                    f"(P(Target)={res.p_target * 100:.1f}%, P(Stop)={res.p_stop * 100:.1f}%, ExpR={res.expected_r:+.2f}R, {res.verdict})"
                )
                return False, {
                    "passed": False,
                    "reason": reason,
                    "metrics": res.to_dict(),
                }

            return True, {
                "passed": True,
                "reason": (
                    f"Time Machine Validated ({res.replays:,} paths in {res.sim_time_ms:.1f}ms | "
                    f"{res.verdict}, ExpR={res.expected_r:+.2f}R, WinOdds={res.p_target * 100:.1f}%)"
                ),
                "metrics": res.to_dict(),
            }
        except Exception as e:
            log.warning("Time Machine validation error: %s (falling back to pass)", e)
            return True, {
                "passed": True,
                "reason": "Time Machine Fallback (Pass)",
                "metrics": {},
            }
