"""Mechanical directional bias + regime score from relative currency strength.

Fully automated - no paid data required. An optional external API can be blended in.
Strength is cached (default 60 s) so it is computed once per scan, not once per symbol.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Dict, Optional, Tuple

import requests

from velarbot.broker.market_data import MarketDataFeed
from velarbot.config.settings import FundamentalSettings

log = logging.getLogger(__name__)

# symbol, base, quote, weight in the strength model
_FX_PAIRS = (
    ("EURUSD", "EUR", "USD", 1.0),
    ("GBPUSD", "GBP", "USD", 1.0),
    ("USDJPY", "USD", "JPY", 1.0),
    ("USDCHF", "USD", "CHF", 0.9),
    ("USDCAD", "USD", "CAD", 0.9),
    ("AUDUSD", "AUD", "USD", 0.9),
    ("NZDUSD", "NZD", "USD", 0.8),
    ("EURJPY", "EUR", "JPY", 0.8),
    ("GBPJPY", "GBP", "JPY", 0.8),
    ("EURGBP", "EUR", "GBP", 0.8),
)
# symbol, key, how strongly the asset's move counts against USD (evaluated in this order)
_ASSET_LINKS = (
    ("XAUUSD", "XAU", 0.6),
    ("BTCUSD", "BTC", 0.4),
    ("ETHUSD", "ETH", 0.4),
    ("US30", "US30", 0.3),
    ("USOIL", "OIL", 0.25),
)
# FX bias: symbol -> (base, quote, strength multiplier)
_FX_BIAS = {
    "EURUSD": ("EUR", "USD", 40),
    "GBPUSD": ("GBP", "USD", 40),
    "USDJPY": ("USD", "JPY", 40),
    "USDCHF": ("USD", "CHF", 40),
    "USDCAD": ("USD", "CAD", 40),
    "AUDUSD": ("AUD", "USD", 38),
    "NZDUSD": ("NZD", "USD", 35),
    "EURJPY": ("EUR", "JPY", 35),
    "GBPJPY": ("GBP", "JPY", 35),
    "EURGBP": ("EUR", "GBP", 35),
}
_FX_DIFF_THRESHOLD = 0.0008
_LOOKBACK = 20


def _cap(value: float) -> float:
    return min(1.0, value)


class FundamentalBiasModel:
    def __init__(self, feed: MarketDataFeed, settings: FundamentalSettings):
        self._feed = feed
        self._cfg = settings
        self._lock = threading.Lock()
        self._cached_at = 0.0
        self._strength: Optional[Dict[str, float]] = None
        self._external_regime: Dict = {}

    # ------------------------------------------------------------ strength model
    def _change(self, symbol: str) -> Optional[float]:
        try:
            closes = self._feed.closes(symbol, "H1", 40)
            if closes is None or len(closes) < _LOOKBACK:
                return None
            return float(
                (closes.iloc[-1] - closes.iloc[-_LOOKBACK]) / closes.iloc[-_LOOKBACK]
            )
        except Exception as exc:
            log.debug("Fundamental change check skipped for %s: %s", symbol, exc)
            return None

    def _compute_internal(self) -> Dict[str, float]:
        scores = {
            k: 0.0
            for k in (
                "USD",
                "EUR",
                "GBP",
                "JPY",
                "CHF",
                "CAD",
                "AUD",
                "NZD",
                "XAU",
                "BTC",
                "ETH",
                "US30",
                "OIL",
            )
        }
        for symbol, base, quote, weight in _FX_PAIRS:
            chg = self._change(symbol)
            if chg is not None:
                scores[base] += chg * weight
                scores[quote] -= chg * weight
        for symbol, key, usd_weight in _ASSET_LINKS:
            chg = self._change(symbol)
            if chg is not None:
                scores[key] += chg
                scores["USD"] -= chg * usd_weight
        return scores

    def _fetch_external(self) -> Optional[dict]:
        """Optional external API. Expected JSON:
        {"scores": {"USD": 0.01, ...}, "regime": {"risk_on": 0.7, "volatility": 0.4}}"""
        if not self._cfg.api_url:
            return None
        try:
            headers = (
                {"Authorization": f"Bearer {self._cfg.api_key}"}
                if self._cfg.api_key
                else {}
            )
            r = requests.get(self._cfg.api_url, headers=headers, timeout=4)
            if r.status_code == 200:
                return r.json()
        except Exception as exc:
            log.warning("External fundamental API failed: %s", exc)
        return None

    def currency_strength(self) -> Dict[str, float]:
        """Score per currency/asset (higher = stronger). Cached."""
        with self._lock:
            if (
                self._strength is None
                or time.time() - self._cached_at > self._cfg.cache_seconds
            ):
                internal = self._compute_internal()
                external = self._fetch_external()
                if (
                    external and "scores" in external
                ):  # blend: 60 % external + 40 % internal
                    for key, value in external["scores"].items():
                        internal[key] = (
                            0.4 * internal[key] + 0.6 * float(value)
                            if key in internal
                            else float(value)
                        )
                self._strength = internal
                self._external_regime = (external or {}).get("regime", {})
                self._cached_at = time.time()
            return dict(self._strength)

    def regime(self) -> Dict[str, float]:
        """Risk-on/off + volatility regime: ``risk_on`` (0-1), ``volatility`` (0-1), ``score`` (-1..+1)."""
        scores = self.currency_strength()
        ext = self._external_regime
        if ext:
            return {
                "risk_on": float(ext.get("risk_on", 0.5)),
                "volatility": float(ext.get("volatility", 0.5)),
                "score": float(ext.get("score", 0.0)),
            }
        usd = scores.get("USD", 0)
        risk_assets = (
            scores.get("XAU", 0)
            + scores.get("BTC", 0)
            + scores.get("US30", 0)
            + scores.get("OIL", 0)
        ) / 4
        risk_on = max(0.0, min(1.0, 0.5 + (risk_assets - usd) * 8))
        volatility = min(1.0, abs(usd) * 15 + abs(risk_assets) * 10)
        return {
            "risk_on": risk_on,
            "volatility": volatility,
            "score": (risk_on - 0.5) * 2,
        }

    # ------------------------------------------------------------ per-symbol bias
    def bias(self, symbol: str) -> Tuple[int, float]:
        """``(direction, strength)``: direction 1 = prefer LONGs, -1 = SHORTs, 0 = neutral;
        strength 0.0 - 1.0."""
        scores = self.currency_strength()
        regime = self.regime()
        bias, strength = 0, 0.0

        if symbol in _FX_BIAS:
            base, quote, mult = _FX_BIAS[symbol]
            diff = scores[base] - scores[quote]
            if abs(diff) > _FX_DIFF_THRESHOLD:
                bias = 1 if diff > 0 else -1
                strength = _cap(abs(diff) * mult)

        elif symbol == "XAUUSD":
            bias, strength = self._directional(scores["XAU"], 0.0015, 25)
            if regime["risk_on"] < 0.35:  # gold also likes risk-off
                bias = 1 if bias >= 0 else bias
                strength = max(strength, 0.4)

        elif symbol in ("BTCUSD", "ETHUSD"):
            bias, strength = self._directional(
                scores["BTC" if symbol == "BTCUSD" else "ETH"], 0.002, 20
            )
            if scores["USD"] < -0.002:
                bias = 1 if bias >= 0 else bias
                strength = max(strength, 0.35)

        elif symbol == "US30":
            bias, strength = self._directional(scores["US30"], 0.001, 30)
            if regime["risk_on"] > 0.65:
                bias = 1 if bias >= 0 else bias
                strength = max(strength, 0.3)

        elif symbol == "USOIL":
            bias, strength = self._directional(scores["OIL"], 0.002, 25)

        return bias, strength

    @staticmethod
    def _directional(score: float, threshold: float, mult: float) -> Tuple[int, float]:
        if score > threshold:
            return 1, _cap(score * mult)
        if score < -threshold:
            return -1, _cap(abs(score) * mult)
        return 0, 0.0
