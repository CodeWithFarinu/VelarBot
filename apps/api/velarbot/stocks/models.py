"""Data models for US and NGX Stocks & Portfolio Management."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class StockQuote:
    symbol: str
    name: str
    market: str  # "US" or "NGX"
    currency: str  # "USD" or "NGN"
    sector: str
    price: float
    change: float
    change_pct: float
    open: float
    high: float
    low: float
    volume: int
    pe_ratio: float
    dividend_yield: float
    market_cap: str
    high_52w: float
    low_52w: float
    is_market_open: bool
    updated_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class StockAnalysis:
    symbol: str
    name: str
    market: str
    currency: str
    current_price: float
    trend: str  # "BULLISH", "BEARISH", "SIDEWAYS_ACCUMULATION"
    rsi: float
    adx: float
    ema20: float
    ema50: float
    support_level: float
    resistance_level: float
    valuation_status: str  # "UNDERVALUED", "FAIR_VALUE", "OVEREXTENDED"
    signal: str  # "STRONG BUY / ACCUMULATE", "BUY ON PULLBACK", "HOLD / MONITOR", "TRIM / TAKE PROFIT", "STOP LOSS"
    confidence_score: float  # 0 to 100%
    entry_zone: str
    stop_loss: float
    take_profit: float
    expected_rr: float
    catalysts: List[str]
    timing_narrative: str
    news_sentiment_score: float = 0.50
    news_sentiment_label: str = "NEUTRAL"
    news_catalyst: str = ""
    insider_sentiment: str = "NEUTRAL / BALANCED"
    prediction_explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PortfolioPosition:
    id: str
    symbol: str
    name: str
    shares: int
    avg_buy_price: float
    current_price: float
    cost_basis: float
    current_value: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    weight_pct: float
    target_weight_pct: float
    currency: str = "NGN"
    sector: str = ""
    dividend_yield: float = 0.0
    action_recommendation: str = "HOLD / MONITOR"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PortfolioSummary:
    total_value: float
    total_cost: float
    total_unrealized_pnl: float
    total_unrealized_pnl_pct: float
    cash_balance: float
    total_equity: float
    currency: str = "NGN"
    positions_count: int = 0
    top_gainer: Optional[str] = None
    top_loser: Optional[str] = None
    last_updated: str = ""
    positions: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
