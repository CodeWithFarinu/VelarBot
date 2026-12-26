"""Shared take-profit helper - stepped RR based on the nearest structure level."""

from __future__ import annotations

# (upper bound of real RR, target RR). Real RR above the last bound targets 4.0.
_RR_STEPS = ((1.8, 2.0), (2.5, 2.0), (3.0, 2.5), (3.5, 3.0), (4.0, 3.5))


def calculate_stepped_tp(
    entry: float, stop_loss: float, structure_level: float, direction: int
) -> float:
    risk = abs(entry - stop_loss)
    if risk <= 0:
        return entry + direction * abs(entry) * 0.01

    reward = (structure_level - entry) if direction == 1 else (entry - structure_level)
    real_rr = reward / risk

    target_rr = next((target for bound, target in _RR_STEPS if real_rr < bound), 4.0)
    final_rr = min(target_rr, max(real_rr, 1.2))

    if direction == 1:
        tp = entry + final_rr * risk
        if structure_level > entry:
            tp = min(tp, structure_level)
    else:
        tp = entry - final_rr * risk
        if structure_level < entry:
            tp = max(tp, structure_level)
    return tp
