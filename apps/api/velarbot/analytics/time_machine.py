"""Empirical Monte Carlo Time Machine Engine.

Adapted from the day-trader-skill Time Machine algorithm (Jakeschincariol/day-trader-skill):
Simulates 5,000 to 10,000 forward paths from prospective trade entries using empirical
bar-to-bar ratio pools drawn from historical candles. Computes mathematical win/loss odds,
expected R-multiples, and statistical trade verdicts before risking a single dollar.
"""

from __future__ import annotations

import logging
import math
import random
import statistics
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
        }


class TimeMachine:
    """Institutional Pre-Execution Outcome Simulator.
    
    Draws empirical (open, high, low, close) / previous_close ratios from historical
    candle distributions to simulate future path evolutions. Conservatively scores
    intrabar stops before targets (if a bar touches both SL and TP, the stop counts).
    """

    BAND_QUANTILES = (0.05, 0.25, 0.50, 0.75, 0.95)
    SAMPLE_PATH_COUNT = 60

    def __init__(self, default_replays: int = 5000, seed: int = 19):
        self.default_replays = default_replays
        self.seed = seed

    @staticmethod
    def build_ratio_pool(df: pd.DataFrame, window_bars: int = 40) -> List[Tuple[float, float, float, float]]:
        """Constructs empirical price ratio vectors from historical bars: (O/C_prev, H/C_prev, L/C_prev, C/C_prev)."""
        pool: List[Tuple[float, float, float, float]] = []
        if df is None or len(df) < 5:
            # Fallback normal variance pool if bars are insufficient
            return [(1.0, 1.0008, 0.9992, 1.0001) for _ in range(30)]

        closes = df["close"].values
        opens = df["open"].values
        highs = df["high"].values
        lows = df["low"].values

        n = len(closes)
        start_idx = max(1, n - 300)

        for i in range(start_idx, n):
            pc = closes[i - 1]
            if pc <= 0:
                continue
            pool.append((
                opens[i] / pc,
                highs[i] / pc,
                lows[i] / pc,
                closes[i] / pc,
            ))

        return pool or [(1.0, 1.0008, 0.9992, 1.0001)]

    def run_simulation(
        self,
        entry: float,
        stop_loss: float,
        take_profit: float,
        direction: int,  # 1 for BUY (Long), -1 for SELL (Short)
        candles_df: pd.DataFrame,
        horizon_bars: int = 36,  # Default 3 hours of 5-min bars (36 bars)
        replays: Optional[int] = None,
        seed: Optional[int] = None,
    ) -> SimulationResult:
        """Executes Monte Carlo forward paths to determine true statistical trade odds."""
        n_replays = replays or self.default_replays
        rng_seed = seed if seed is not None else self.seed
        is_long = direction >= 1

        risk = abs(entry - stop_loss)
        reward = abs(take_profit - entry)
        if risk <= 1e-6:
            risk = max(entry * 0.001, 1e-4)
        target_r = round(reward / risk, 3)

        pool = self.build_ratio_pool(candles_df)
        pool_len = len(pool)

        rng = random.Random(rng_seed)
        choice = rng.choice

        outcomes: List[str] = []
        final_prices: List[float] = []
        sample_paths: List[List[float]] = []

        for rep in range(n_replays):
            p = entry
            outcome: Optional[str] = None
            save_path = rep < self.SAMPLE_PATH_COUNT
            current_path = [entry] if save_path else None

            for _ in range(horizon_bars):
                o_r, h_r, l_r, c_r = choice(pool)
                hi = p * h_r
                lo = p * l_r
                cl = p * c_r

                if outcome is None:
                    if is_long:
                        # Conservative rule: stop checked first if both touched
                        if lo <= stop_loss:
                            outcome = "stop"
                        elif hi >= take_profit:
                            outcome = "target"
                    else:
                        if hi >= stop_loss:
                            outcome = "stop"
                        elif lo <= take_profit:
                            outcome = "target"

                p = cl
                if save_path and current_path is not None:
                    current_path.append(round(p, 5 if entry < 10 else 2))

            outcomes.append(outcome or "close")
            final_prices.append(p)
            if save_path and current_path is not None:
                sample_paths.append(current_path)

        # Probabilities
        cnt_target = outcomes.count("target")
        cnt_stop = outcomes.count("stop")
        cnt_close = outcomes.count("close")

        p_target = round(cnt_target / n_replays, 4)
        p_stop = round(cnt_stop / n_replays, 4)
        p_neither = round(cnt_close / n_replays, 4)

        # Green finish probability
        green_count = sum(
            1 for o, p in zip(outcomes, final_prices)
            if o == "target" or (o == "close" and ((p > entry) if is_long else (p < entry)))
        )
        p_green = round(green_count / n_replays, 4)

        # Expected R calculation
        r_multiples: List[float] = []
        for o, p in zip(outcomes, final_prices):
            if o == "target":
                r_multiples.append(target_r)
            elif o == "stop":
                r_multiples.append(-1.0)
            else:
                r_multiples.append(((p - entry) if is_long else (entry - p)) / risk)

        expected_r = round(float(np.mean(r_multiples)), 3)

        # Percentiles
        sorted_closes = sorted(final_prices)
        n_closes = len(sorted_closes)
        def pct(q: float) -> float:
            idx = min(n_closes - 1, max(0, int(q * n_closes)))
            return sorted_closes[idx]

        median_close = round(pct(0.50), 5 if entry < 10 else 2)
        p5_close = round(pct(0.05), 5 if entry < 10 else 2)
        p95_close = round(pct(0.95), 5 if entry < 10 else 2)

        # Fan-chart quantile bands (across 600 paths)
        band_paths_count = min(600, n_replays)
        rng_band = random.Random(rng_seed + 101)
        band_trajectories: List[List[float]] = []
        for _ in range(band_paths_count):
            p = entry
            traj = [entry]
            for _ in range(horizon_bars):
                _, _, _, c_r = rng_band.choice(pool)
                p = p * c_r
                traj.append(p)
            band_trajectories.append(traj)

        bands: List[List[float]] = []
        for step in range(horizon_bars + 1):
            col = sorted(band_trajectories[b][step] for b in range(band_paths_count))
            col_len = len(col)
            bands.append([
                round(col[min(col_len - 1, int(q * col_len))], 5 if entry < 10 else 2)
                for q in self.BAND_QUANTILES
            ])

        # Mathematical Edge Verdict
        # Breakeven win rate for target R is: 1.0 / (1.0 + target_R)
        be_win_rate = 1.0 / (1.0 + max(target_r, 0.1))
        decided_replays = cnt_target + cnt_stop
        target_share = (cnt_target / decided_replays) if decided_replays > 0 else 0.5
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

        confidence = round(min(99.0, max(15.0, (target_share * 60.0) + (p_green * 40.0))), 1)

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
        )

    def validate_signal(
        self,
        symbol: str,
        entry: float,
        stop_loss: float,
        take_profit: float,
        direction: int,
        candles_df: pd.DataFrame,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Pre-trade mathematical gatekeeper: rejects entries with negative empirical expectancy."""
        try:
            res = self.run_simulation(
                entry=entry,
                stop_loss=stop_loss,
                take_profit=take_profit,
                direction=direction,
                candles_df=candles_df,
                horizon_bars=24,  # 2 hours of 5m bars
                replays=2500,     # Fast inline execution check
            )

            # Rejection conditions:
            # 1. Expected R is negative
            # 2. Replay strongly leans toward stop
            # 3. Stop probability is substantially higher than target probability
            if res.expected_r < -0.02 or res.verdict == "LEANS TOWARD STOP" or res.p_stop > (res.p_target * 1.35):
                reason = (
                    f"Time Machine Filter: Negative empirical expectancy "
                    f"(P(Target)={res.p_target*100:.1f}%, P(Stop)={res.p_stop*100:.1f}%, ExpR={res.expected_r:+.2f}R, {res.verdict})"
                )
                return False, {"passed": False, "reason": reason, "metrics": res.to_dict()}

            return True, {
                "passed": True,
                "reason": f"Time Machine Validated ({res.verdict}, ExpR={res.expected_r:+.2f}R, WinOdds={res.p_target*100:.1f}%)",
                "metrics": res.to_dict(),
            }
        except Exception as e:
            log.warning("Time Machine validation error: %s (falling back to pass)", e)
            return True, {"passed": True, "reason": "Time Machine Fallback (Pass)", "metrics": {}}
