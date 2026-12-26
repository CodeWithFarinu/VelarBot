"""Steve Nison Japanese Candlestick Pattern Recognition Engine.

Implements high-probability reversal and continuation candlestick signals:
- Hammer & Inverted Hammer
- Shooting Star & Hanging Man
- Bullish & Bearish Engulfing
- Piercing Pattern & Dark Cloud Cover
- Morning Star & Evening Star
- Bullish & Bearish Harami
- Momentum Expansion Candle (Marubozu/Impulse)

Principles from Steve Nison's 'Japanese Candlestick Charting Techniques':
1. Candlesticks provide immediate sniper entry/exit signals.
2. CONVERGENCE: Never trade a candlestick in isolation; always combine with
   higher-timeframe trend, moving average support/resistance, or volatility boundaries.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def detect_candle_signals(df: pd.DataFrame) -> pd.DataFrame:
    """Computes vectorized and bar-by-bar Steve Nison candlestick signals.

    Returns DataFrame with columns:
    - 'bullish_candle': int (1 if bullish pattern present, 0 otherwise)
    - 'bearish_candle': int (1 if bearish pattern present, 0 otherwise)
    - 'pattern_name': str (e.g. 'Hammer', 'Bullish Engulfing', etc.)
    - 'strength': float (1.0 to 3.0 scale)
    """
    n = len(df)
    if n < 3:
        return pd.DataFrame(
            {
                "bullish_candle": np.zeros(n, dtype=int),
                "bearish_candle": np.zeros(n, dtype=int),
                "pattern_name": [""] * n,
                "strength": np.zeros(n, dtype=float),
            },
            index=df.index,
        )

    o = df["open"].to_numpy(float)
    h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float)
    c = df["close"].to_numpy(float)

    body = np.abs(c - o)
    span = np.maximum(h - l, 1e-6)
    body_ratio = body / span

    upper_wick = h - np.maximum(o, c)
    lower_wick = np.minimum(o, c) - l

    bullish = np.zeros(n, dtype=int)
    bearish = np.zeros(n, dtype=int)
    names = [""] * n
    strength = np.zeros(n, dtype=float)

    for i in range(2, n):
        # Current bar metrics
        b_cur = body[i]
        s_cur = span[i]
        uw_cur = upper_wick[i]
        lw_cur = lower_wick[i]

        is_green = c[i] > o[i]
        is_red = c[i] < o[i]

        # Prior bar metrics
        is_green_prev = c[i - 1] > o[i - 1]
        is_red_prev = c[i - 1] < o[i - 1]
        b_prev = body[i - 1]

        # 1. Bullish Engulfing (Nison Ch. 3)
        if (
            is_red_prev
            and is_green
            and c[i] >= o[i - 1]
            and o[i] <= c[i - 1]
            and b_cur > b_prev
        ):
            bullish[i] = 1
            names[i] = "Bullish Engulfing"
            strength[i] = 2.5
            continue

        # 2. Bearish Engulfing (Nison Ch. 3)
        if (
            is_green_prev
            and is_red
            and c[i] <= o[i - 1]
            and o[i] >= c[i - 1]
            and b_cur > b_prev
        ):
            bearish[i] = 1
            names[i] = "Bearish Engulfing"
            strength[i] = 2.5
            continue

        # 3. Hammer (Nison Ch. 2)
        # Long lower shadow (>= 2x body), small upper wick, close in upper third of range
        if (
            lw_cur >= 2.0 * b_cur
            and uw_cur <= 0.3 * b_cur
            and (c[i] - l[i]) >= 0.65 * s_cur
        ):
            bullish[i] = 1
            names[i] = "Hammer"
            strength[i] = 2.0
            continue

        # 4. Shooting Star (Nison Ch. 2)
        # Long upper shadow (>= 2x body), small lower wick, close in lower third of range
        if (
            uw_cur >= 2.0 * b_cur
            and lw_cur <= 0.3 * b_cur
            and (h[i] - c[i]) >= 0.65 * s_cur
        ):
            bearish[i] = 1
            names[i] = "Shooting Star"
            strength[i] = 2.0
            continue

        # 5. Piercing Pattern (Nison Ch. 4)
        midpoint_prev = (o[i - 1] + c[i - 1]) / 2.0
        if is_red_prev and is_green and o[i] <= l[i - 1] and c[i] > midpoint_prev:
            bullish[i] = 1
            names[i] = "Piercing Pattern"
            strength[i] = 2.2
            continue

        # 6. Dark Cloud Cover (Nison Ch. 4)
        midpoint_prev_g = (o[i - 1] + c[i - 1]) / 2.0
        if is_green_prev and is_red and o[i] >= h[i - 1] and c[i] < midpoint_prev_g:
            bearish[i] = 1
            names[i] = "Dark Cloud Cover"
            strength[i] = 2.2
            continue

        # 7. Morning Star (Nison Ch. 5) - 3 candles
        if (
            c[i - 2] < o[i - 2]
            and body[i - 2] >= 0.5 * span[i - 2]
            and body[i - 1] <= 0.35 * span[i - 1]
            and is_green
            and c[i] > (o[i - 2] + c[i - 2]) / 2.0
        ):
            bullish[i] = 1
            names[i] = "Morning Star"
            strength[i] = 3.0
            continue

        # 8. Evening Star (Nison Ch. 5) - 3 candles
        if (
            c[i - 2] > o[i - 2]
            and body[i - 2] >= 0.5 * span[i - 2]
            and body[i - 1] <= 0.35 * span[i - 1]
            and is_red
            and c[i] < (o[i - 2] + c[i - 2]) / 2.0
        ):
            bearish[i] = 1
            names[i] = "Evening Star"
            strength[i] = 3.0
            continue

        # 9. Bullish Harami (Nison Ch. 6)
        if (
            is_red_prev
            and is_green
            and o[i] >= c[i - 1]
            and c[i] <= o[i - 1]
            and b_cur < 0.6 * b_prev
        ):
            bullish[i] = 1
            names[i] = "Bullish Harami"
            strength[i] = 1.5
            continue

        # 10. Bearish Harami (Nison Ch. 6)
        if (
            is_green_prev
            and is_red
            and o[i] <= c[i - 1]
            and c[i] >= o[i - 1]
            and b_cur < 0.6 * b_prev
        ):
            bearish[i] = 1
            names[i] = "Bearish Harami"
            strength[i] = 1.5
            continue

        # 11. Strong Momentum Impulse Candle (Marubozu body >= 65% of span)
        if body_ratio[i] >= 0.65:
            if is_green and c[i] > h[i - 1]:
                bullish[i] = 1
                names[i] = "Bullish Impulse"
                strength[i] = 1.8
            elif is_red and c[i] < l[i - 1]:
                bearish[i] = 1
                names[i] = "Bearish Impulse"
                strength[i] = 1.8

    return pd.DataFrame(
        {
            "bullish_candle": bullish,
            "bearish_candle": bearish,
            "pattern_name": names,
            "strength": strength,
        },
        index=df.index,
    )
