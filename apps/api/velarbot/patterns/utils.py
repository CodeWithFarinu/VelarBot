from __future__ import annotations

import numpy as np
import pandas as pd


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    prev = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev).abs(),
            (df["low"] - prev).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.rolling(period, min_periods=1).mean()


def pivots(df: pd.DataFrame, order: int) -> tuple[list[int], list[int]]:
    highs = df["high"].to_numpy(float)
    lows = df["low"].to_numpy(float)
    hi, lo = [], []
    for i in range(order, len(df) - order):
        hw = highs[i - order : i + order + 1]
        lw = lows[i - order : i + order + 1]
        if highs[i] >= hw.max() and highs[i] > hw[:order].max():
            hi.append(i)
        if lows[i] <= lw.min() and lows[i] < lw[:order].min():
            lo.append(i)
    return hi, lo


def line_value(x1: int, y1: float, x2: int, y2: float, x: int) -> float:
    if x2 == x1:
        return float(y2)
    return float(y1 + (y2 - y1) * ((x - x1) / (x2 - x1)))


def red_line(
    a: int,
    b: int,
    df: pd.DataFrame,
    price_a: float,
    price_b: float,
    dashed: bool = False,
    color: str = "#ef4444",
    width: int = 3,
    **kwargs,
) -> dict:
    idx_a = min(max(0, a), len(df) - 1)
    idx_b = min(max(0, b), len(df) - 1)
    return {
        "color": color,
        "width": width,
        "style": "dashed" if dashed else "solid",
        "points": [
            {
                "index": a,
                "time": int(pd.Timestamp(df.index[idx_a]).timestamp()),
                "price": float(price_a),
            },
            {
                "index": b,
                "time": int(pd.Timestamp(df.index[idx_b]).timestamp()),
                "price": float(price_b),
            },
        ],
    }


def clamp_score(value: float) -> int:
    return max(0, min(99, int(round(value))))
