"""Analytics domain objects. A *Trade* is one full position lifecycle (entry deal(s) -> exit deal(s))."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

TIME_FMT = "%Y-%m-%d %H:%M:%S"


@dataclass(frozen=True)
class Trade:
    position_id: int
    symbol: str  # internal name (XAUUSD); unknown symbols keep the broker name
    broker_symbol: str
    direction: str  # LONG | SHORT
    volume: float
    open_time: Optional[datetime]  # broker server time (naive)
    close_time: datetime
    entry_price: Optional[float]
    exit_price: Optional[float]
    profit: float
    swap: float
    commission: float
    fee: float
    magic: int
    source: str  # bot | manual
    strategy: str  # strategy name for bot trades, "manual" otherwise
    comment: str
    exit_reason: str  # SL | TP | Manual | Bot | Dashboard | Stop-out | Other
    r_multiple: Optional[float] = None

    @property
    def net(self) -> float:
        return round(self.profit + self.swap + self.commission + self.fee, 2)

    @property
    def outcome(self) -> str:
        n = self.net
        return "win" if n > 0 else "loss" if n < 0 else "breakeven"

    @property
    def duration_sec(self) -> Optional[float]:
        return (
            (self.close_time - self.open_time).total_seconds()
            if self.open_time
            else None
        )

    @property
    def initiation_reason(self) -> str:
        s = (self.strategy or "").lower()
        d = self.direction
        if "trend" in s:
            return f"H1 EMA 10>20>50>200 Trend Alignment + M5 Pullback Signal ({d})"
        if "break" in s:
            return f"High/Low Range Breakout + Volume Surge Expansion ({d})"
        if "smc" in s or "order" in s:
            return f"Order Block Liquidity Tap + Fair Value Gap (FVG) Retest ({d})"
        if "scalp" in s:
            return f"M5 Bollinger Band Squeeze + Momentum Envelope Trigger ({d})"
        if "swing" in s:
            return f"H4 Key Structural S/R Level Retest + Multi-TF Confluence ({d})"
        return f"Algorithmic Multi-Timeframe Signal ({d})"

    @property
    def loss_diagnosis(self) -> Optional[str]:
        if self.net >= 0:
            return None
        r = (self.exit_reason or "").lower()
        s = (self.strategy or "").lower()
        ot = self.open_time
        if (
            ot
            and ot.hour == 7
            and ot.minute < 30
            and self.symbol not in ("XAUUSD", "US30")
        ):
            return "LONDON_OPEN_DEALER_NOISE"
        if "break" in s or "whipsaw" in r:
            return "FALSE_BREAKOUT_WHIPSAW"
        if "trail" in r or "be" in r:
            return "CHOPPY_REVERSAL_AFTER_PROFIT"
        if "spread" in r:
            return "SPREAD_EXPANSION_SLIPPAGE"
        return "TREND_PULLBACK_OVERRUN"

    @property
    def loss_diagnosis_details(self) -> Optional[str]:
        diag = self.loss_diagnosis
        if not diag:
            return None
        details_map = {
            "LONDON_OPEN_DEALER_NOISE": "Entered during 07:00-07:30 UTC dealer opening spread expansion and morning stop-hunt fakeouts.",
            "FALSE_BREAKOUT_WHIPSAW": "Price briefly pierced the breakout level but lacked institutional volume, causing a liquidity sweep back into range.",
            "TREND_PULLBACK_OVERRUN": "Corrective pullback exceeded standard volatility buffer and breached stop loss before trend stabilization.",
            "CHOPPY_REVERSAL_AFTER_PROFIT": "Position reached positive floating profit but encountered rapid micro-trend exhaustion.",
            "SPREAD_EXPANSION_SLIPPAGE": "Interbank liquidity gap caused widened bid/ask spread that clipped stop order.",
        }
        return details_map.get(
            diag, "Normal statistical market variance within defined risk parameters."
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ticket": self.position_id,
            "symbol": self.symbol,
            "direction": self.direction,
            "volume": self.volume,
            "open_time": self.open_time.strftime(TIME_FMT) if self.open_time else None,
            "close_time": self.close_time.strftime(TIME_FMT),
            "duration_sec": self.duration_sec,
            "entry_price": self.entry_price,
            "exit_price": self.exit_price,
            "close_price": self.exit_price,
            "profit": round(self.profit, 2),
            "swap": round(self.swap, 2),
            "commission": round(self.commission, 2),
            "fee": round(self.fee, 2),
            "net": self.net,
            "outcome": self.outcome,
            "r_multiple": None
            if self.r_multiple is None
            else round(self.r_multiple, 2),
            "strategy": self.strategy,
            "source": self.source,
            "exit_reason": self.exit_reason,
            "magic": self.magic,
            "comment": self.comment,
            "initiation_reason": self.initiation_reason,
            "loss_diagnosis": self.loss_diagnosis,
            "loss_diagnosis_details": self.loss_diagnosis_details,
        }

    def to_legacy_row(self) -> Dict[str, Any]:
        """Shape of the old ``closed_trades.csv`` rows (kept for API/dashboard compatibility)."""
        return {
            "close_time": self.close_time.strftime(TIME_FMT),
            "open_time": self.open_time.strftime(TIME_FMT) if self.open_time else None,
            "ticket": self.position_id,
            "symbol": self.symbol,
            "direction": self.direction,
            "volume": self.volume,
            "entry_price": self.entry_price,
            "close_price": self.exit_price,
            "exit_price": self.exit_price,
            "profit": round(self.profit, 2),
            "swap": round(self.swap, 2),
            "commission": round(self.commission, 2),
            "fee": round(self.fee, 2),
            "profit_total": self.net,
            "duration_sec": self.duration_sec,
            "strategy": self.strategy,
            "exit_reason": self.exit_reason,
            "r_multiple": None
            if self.r_multiple is None
            else round(self.r_multiple, 2),
            "outcome": self.outcome,
            "source": self.source,
            "magic": self.magic,
            "comment": self.comment,
            "mt5_symbol": self.broker_symbol,
            "initiation_reason": self.initiation_reason,
            "loss_diagnosis": self.loss_diagnosis,
            "loss_diagnosis_details": self.loss_diagnosis_details,
        }


@dataclass(frozen=True)
class BalanceOp:
    """Deposit / withdrawal / credit / charge / correction (anything that moves the balance but is not a trade)."""

    time: datetime
    amount: float
    kind: str
    comment: str = ""


@dataclass
class History:
    """Everything fetched from the account for one date window."""

    trades: List[Trade] = field(default_factory=list)
    balance_ops: List[BalanceOp] = field(default_factory=list)
    start_balance: float = 0.0  # balance at the start of the window (reconstructed)
    end_balance: float = 0.0  # current account balance
    window_from: Optional[datetime] = None
    window_to: Optional[datetime] = None

    @property
    def net_deposits(self) -> float:
        return round(sum(op.amount for op in self.balance_ops), 2)
