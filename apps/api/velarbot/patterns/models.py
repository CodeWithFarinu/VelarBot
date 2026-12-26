from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class PatternPoint:
    index: int
    time: int
    price: float
    role: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "time": self.time,
            "price": self.price,
            "role": self.role,
        }


@dataclass
class PatternMatch:
    pattern: str
    direction: str
    status: str
    confidence: int
    start_index: int
    end_index: int
    confirmation_index: Optional[int]
    points: List[PatternPoint]
    lines: List[Dict[str, Any]] = field(default_factory=list)
    neckline: Optional[Dict[str, Any]] = None
    breakout_price: Optional[float] = None
    target: Optional[float] = None
    invalidation: Optional[float] = None
    detected_at: Optional[int] = None
    weight: float = 0.0

    @property
    def key(self) -> str:
        return f"{self.pattern}:{self.confirmation_index}:{self.start_index}:{self.end_index}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pattern": self.pattern,
            "direction": self.direction,
            "status": self.status,
            "confidence": self.confidence,
            "start_index": self.start_index,
            "end_index": self.end_index,
            "confirmation_index": self.confirmation_index,
            "points": [p.to_dict() for p in self.points],
            "lines": self.lines,
            "neckline": self.neckline,
            "breakout_price": self.breakout_price,
            "target": self.target,
            "invalidation": self.invalidation,
            "detected_at": self.detected_at,
            "weight": self.weight,
        }
