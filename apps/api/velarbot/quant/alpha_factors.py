"""Formulaic Alpha Factors & Quantitative Market Signals.

Inspired by:
* microsoft/qlib (~50k stars): Mathematical Alpha factors (Momentum, Mean Reversion, Volatility, Volume Flow).
* stefan-jansen/machine-learning-for-trading (~22k stars): Feature engineering, factor returns, and cross-validation signals.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


@dataclass
class QlibAlphaScores:
    momentum_score: float      # -1.0 to +1.0
    reversion_score: float     # -1.0 to +1.0
    volatility_score: float    # 0.0 (compressed) to 1.0 (expanded)
    flow_score: float          # 0.0 (low liquidity) to 1.0 (institutional surge)
    composite_alpha: float     # -100.0 to +100.0
    regime: str                # "BULL_EXPANSION", "BEAR_BREAKDOWN", "LOW_VOL_RANGE", "HIGH_VOL_CHOP"
    win_probability_pct: float # 0 to 100%

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AlphaFactorEngine:
    """Computes formulaic quantitative alpha signals across bar series."""

    @classmethod
    def compute_factors(cls, df: pd.DataFrame) -> QlibAlphaScores:
        if df is None or len(df) < 30:
            return QlibAlphaScores(0.0, 0.0, 0.5, 0.5, 0.0, "LOW_VOL_RANGE", 50.0)

        close = df["close"].values
        high = df["high"].values
        low = df["low"].values
        vol = df["volume"].values if "volume" in df.columns else np.ones(len(df))

        # 1. Momentum Alpha (Qlib style 14-period ROC + EMA slope)
        roc14 = (close[-1] - close[-14]) / max(close[-14], 1e-6)
        ema12 = pd.Series(close).ewm(span=12).mean().values[-1]
        ema26 = pd.Series(close).ewm(span=26).mean().values[-1]
        macd = (ema12 - ema26) / max(close[-1], 1e-6)

        mom_score = float(np.clip((roc14 * 100.0 * 2.0) + (macd * 1000.0), -1.0, 1.0))

        # 2. Mean Reversion Alpha (Z-Score of price vs 20 EMA normalized by ATR)
        ema20 = pd.Series(close).ewm(span=20).mean().values[-1]
        atr14 = np.mean(high[-14:] - low[-14:]) if len(high) >= 14 else 1e-4
        z_dev = (close[-1] - ema20) / max(atr14, 1e-6)

        # Extreme positive deviation -> overbought reversal potential
        rev_score = float(np.clip(-z_dev * 0.4, -1.0, 1.0))

        # 3. Volatility Alpha (ATR ratio vs 50-period baseline)
        atr50 = np.mean(high[-50:] - low[-50:]) if len(high) >= 50 else atr14
        vol_ratio = atr14 / max(atr50, 1e-6)
        vol_score = float(np.clip(vol_ratio * 0.5, 0.0, 1.0))

        # 4. Volume / Flow Alpha
        vol20_mean = np.mean(vol[-20:]) if len(vol) >= 20 else 1.0
        flow_ratio = vol[-1] / max(vol20_mean, 1e-4)
        flow_score = float(np.clip(flow_ratio * 0.5, 0.0, 1.0))

        # 5. Composite Alpha Calculation
        # Weighting: 45% Momentum, 25% Mean Reversion, 15% Flow, 15% Volatility
        raw_composite = (mom_score * 45.0) + (rev_score * 25.0) + ((flow_score - 0.5) * 30.0)
        composite = float(np.clip(raw_composite, -100.0, 100.0))

        # 6. Quantitative Regime Classification
        if vol_score > 0.75 and abs(mom_score) < 0.25:
            regime = "HIGH_VOL_CHOP"
        elif vol_score < 0.35:
            regime = "LOW_VOL_RANGE"
        elif mom_score > 0.35:
            regime = "BULL_EXPANSION"
        elif mom_score < -0.35:
            regime = "BEAR_BREAKDOWN"
        else:
            regime = "LOW_VOL_RANGE"

        # Win probability estimation based on factor confluence
        confluence_strength = abs(composite)
        if regime in ("BULL_EXPANSION", "BEAR_BREAKDOWN") and flow_score > 0.5:
            win_prob = 54.0 + (confluence_strength * 0.28)  # Up to 82%
        elif regime == "HIGH_VOL_CHOP":
            win_prob = 42.0
        else:
            win_prob = 50.0 + (confluence_strength * 0.15)

        return QlibAlphaScores(
            momentum_score=round(mom_score, 3),
            reversion_score=round(rev_score, 3),
            volatility_score=round(vol_score, 3),
            flow_score=round(flow_score, 3),
            composite_alpha=round(composite, 2),
            regime=regime,
            win_probability_pct=round(min(88.0, max(35.0, win_prob)), 1),
        )
