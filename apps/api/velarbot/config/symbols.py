"""Symbol catalogue: internal names <-> broker names, per-symbol tuning, correlation groups."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional, Tuple

DEFAULT_SYMBOLS: Tuple[str, ...] = (
    "XAUUSD",
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "GBPJPY",
    "EURJPY",
    "AUDUSD",
    "USDCAD",
    "USDCHF",
    "NZDUSD",
    "EURGBP",
    "BTCUSD",
    "ETHUSD",
    "US30",
    "USOIL",
)

DEFAULT_SPREADS: Dict[str, float] = {
    "EURUSD": 0.00015,
    "GBPUSD": 0.00020,
    "USDJPY": 0.015,
    "GBPJPY": 0.025,
    "EURJPY": 0.020,
    "AUDUSD": 0.00018,
    "USDCAD": 0.00020,
    "USDCHF": 0.00018,
    "NZDUSD": 0.00022,
    "EURGBP": 0.00020,
    "XAUUSD": 0.30,
    "BTCUSD": 15.0,
    "ETHUSD": 1.5,
    "US30": 2.0,
    "USOIL": 0.03,
}

DEFAULT_MIN_ATR_PCT: Dict[str, float] = {
    "EURUSD": 0.00012,
    "GBPUSD": 0.00012,
    "USDJPY": 0.00012,
    "GBPJPY": 0.00015,
    "EURJPY": 0.00015,
    "AUDUSD": 0.00014,
    "USDCAD": 0.00014,
    "USDCHF": 0.00014,
    "NZDUSD": 0.00016,
    "EURGBP": 0.00014,
    "XAUUSD": 0.00025,
    "BTCUSD": 0.00040,
    "ETHUSD": 0.00040,
    "US30": 0.00015,
    "USOIL": 0.00040,
}

DEFAULT_MIN_STOP_DISTANCE: Dict[str, float] = {
    "EURUSD": 0.0014,  # 14 pips
    "GBPUSD": 0.0016,  # 16 pips
    "USDJPY": 0.20,  # 20 pips
    "GBPJPY": 0.28,  # 28 pips
    "EURJPY": 0.22,  # 22 pips
    "AUDUSD": 0.0015,  # 15 pips
    "USDCAD": 0.0016,  # 16 pips
    "USDCHF": 0.0015,  # 15 pips
    "NZDUSD": 0.0016,  # 16 pips
    "EURGBP": 0.0014,  # 14 pips
    "XAUUSD": 5.00,  # $5.00 (50 pips) on Gold - unlocks clean 0.01-lot pullback stops on $1k balance
    "BTCUSD": 350.0,  # $350 on Bitcoin
    "ETHUSD": 25.0,  # $25 on Ethereum
    "US30": 80.0,  # 80 points on Dow Jones
    "USOIL": 0.75,  # $0.75 on Crude Oil
}

DEFAULT_CORRELATION_GROUPS: Tuple[FrozenSet[str], ...] = (
    frozenset({"EURUSD", "GBPUSD", "EURJPY", "GBPJPY", "EURGBP"}),
    frozenset({"USDJPY", "EURJPY", "GBPJPY"}),
    frozenset({"AUDUSD", "NZDUSD"}),
    frozenset({"USDCAD", "USDCHF"}),
    frozenset({"XAUUSD"}),
    frozenset({"BTCUSD", "ETHUSD"}),
    frozenset({"US30"}),
    frozenset({"USOIL"}),
)

DEFAULT_CURRENCIES: Dict[str, FrozenSet[str]] = {
    "EURUSD": frozenset({"EUR", "USD"}),
    "GBPUSD": frozenset({"GBP", "USD"}),
    "USDJPY": frozenset({"USD", "JPY"}),
    "GBPJPY": frozenset({"GBP", "JPY"}),
    "EURJPY": frozenset({"EUR", "JPY"}),
    "AUDUSD": frozenset({"AUD", "USD"}),
    "USDCAD": frozenset({"USD", "CAD"}),
    "USDCHF": frozenset({"USD", "CHF"}),
    "NZDUSD": frozenset({"NZD", "USD"}),
    "EURGBP": frozenset({"EUR", "GBP"}),
    "XAUUSD": frozenset({"XAU", "USD"}),
    "BTCUSD": frozenset({"BTC", "USD"}),
    "ETHUSD": frozenset({"ETH", "USD"}),
    "US30": frozenset({"US30", "USD"}),
    "USOIL": frozenset({"USOIL", "USD"}),
}

DEFAULT_OVERRIDES: Dict[str, str] = {
    "US30": "US30.std",
    "USOIL": "WTI.m",
}

FALLBACK_SPREAD = 0.00015
FALLBACK_MIN_ATR_PCT = 0.0003


@dataclass(frozen=True)
class SymbolCatalog:
    """Single source of truth for everything symbol-related.

    ``suffix`` is the broker's symbol suffix (Exness/JustMarkets Standard uses ``.m``). ``overrides``
    handles brokers whose names do not follow a plain suffix rule (e.g. US30.std, WTI.m).
    """

    symbols: Tuple[str, ...] = DEFAULT_SYMBOLS
    suffix: str = ".m"
    overrides: Dict[str, str] = field(default_factory=lambda: dict(DEFAULT_OVERRIDES))
    spreads: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_SPREADS))
    min_atr_pct: Dict[str, float] = field(
        default_factory=lambda: dict(DEFAULT_MIN_ATR_PCT)
    )
    min_stop_distances: Dict[str, float] = field(
        default_factory=lambda: dict(DEFAULT_MIN_STOP_DISTANCE)
    )
    correlation_groups: Tuple[FrozenSet[str], ...] = DEFAULT_CORRELATION_GROUPS
    currencies: Dict[str, FrozenSet[str]] = field(
        default_factory=lambda: dict(DEFAULT_CURRENCIES)
    )

    # ---- name translation -------------------------------------------------
    def to_broker(self, symbol: str) -> str:
        if symbol in self.overrides:
            return self.overrides[symbol]
        if self.suffix and symbol.endswith(self.suffix):
            return symbol
        if symbol in self.symbols:
            return symbol + self.suffix
        return symbol

    def to_internal(self, broker_symbol: str) -> str:
        """Broker symbol -> internal name. Unknown symbols are returned untouched,
        so history from other instruments/accounts is still reported."""
        for broker, internal in self._reverse().items():
            if broker == broker_symbol:
                return internal
        if broker_symbol in self.symbols:
            return broker_symbol
        if self.suffix and broker_symbol.endswith(self.suffix):
            stripped = broker_symbol[: -len(self.suffix)]
            if stripped in self.symbols:
                return stripped
        # Fallback: support both .m, _m, m and other common broker suffixes seamlessly
        for suf in (self.suffix, ".m", "_m", "m", ".raw", ".pro", ".ecn"):
            if suf and broker_symbol.endswith(suf):
                cand = broker_symbol[: -len(suf)]
                if cand in self.symbols:
                    return cand
        return broker_symbol

    def _reverse(self) -> Dict[str, str]:
        return {self.to_broker(s): s for s in self.symbols}

    # ---- per-symbol tuning ------------------------------------------------
    def spread(self, symbol: str, default: Optional[float] = None) -> float:
        return self.spreads.get(symbol, FALLBACK_SPREAD if default is None else default)

    def min_atr(self, symbol: str) -> float:
        return self.min_atr_pct.get(symbol, FALLBACK_MIN_ATR_PCT)

    def min_stop_distance(self, symbol: str) -> float:
        clean = self.to_internal(symbol)
        return self.min_stop_distances.get(clean, 0.0012)

    def currencies_of(self, symbol: str) -> FrozenSet[str]:
        return self.currencies.get(symbol, frozenset())

    def correlated_groups(self, symbol: str) -> List[FrozenSet[str]]:
        return [g for g in self.correlation_groups if symbol in g]
