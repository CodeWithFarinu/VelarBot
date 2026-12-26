"""Gemini AI Trading Intelligence Monitor & Pre-Trade Analyst.

Uses Google's Gemini REST API (when GEMINI_API_KEY is configured) to provide:
1. Pre-trade confirmation: synthesizes multi-timeframe technicals, live breaking news,
   economic calendar events, and historical symbol/strategy win rates to veto low-quality
   setups before capital is risked.
2. Live open-position monitoring: evaluates profitable positions to decide whether to
   HOLD for Take Profit, TIGHTEN_SL behind momentum, or CLOSE_PROFIT to lock in daily
   target gains when reversal risk is elevated.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from velarbot.config.settings import GeminiSettings

log = logging.getLogger(__name__)

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"


class GeminiMonitor:
    """Stateless-friendly Gemini AI analyst with built-in caching and graceful fallback."""

    def __init__(self, settings: Optional[GeminiSettings] = None):
        self._cfg = settings or GeminiSettings()
        self._last_pos_check: Dict[int, float] = {}
        self._pretrade_cache: Dict[str, tuple[float, Dict[str, Any]]] = {}

    @property
    def is_active(self) -> bool:
        return bool(self._cfg.enabled and self._cfg.api_key)

    def _call_gemini(
        self, prompt: str, timeout: float = 7.0, use_search: bool = False
    ) -> Optional[Dict[str, Any]]:
        if not self.is_active:
            return None
        url = GEMINI_API_URL.format(model=self._cfg.model, key=self._cfg.api_key)
        payload: Dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.15,
                "maxOutputTokens": 384,
                "responseMimeType": "application/json",
            },
        }
        if use_search and getattr(self._cfg, "use_google_search", True):
            payload["tools"] = [{"google_search": {}}]

        def _send(body_dict: Dict[str, Any]) -> Optional[Dict[str, Any]]:
            req = urllib.request.Request(
                url,
                data=json.dumps(body_dict).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            text = (
                body.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            if not text:
                return None
            return json.loads(text)

        try:
            return _send(payload)
        except Exception as exc:
            if "tools" in payload:
                payload.pop("tools", None)
                try:
                    return _send(payload)
                except Exception:
                    pass
            log.debug("Gemini API fallback triggered: %s", exc)
            return None

    def evaluate_pre_trade(
        self,
        symbol: str,
        strategy: str,
        direction_label: str,
        entry: float,
        stop_loss: float,
        take_profit: float,
        rr: float,
        market_snapshot: Dict[str, Any],
        headlines: List[Dict[str, Any]],
        calendar_events: List[Dict[str, str]],
        edge_snapshot: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Validate a candidate trade setup with Gemini AI before execution."""
        if not self.is_active or not self._cfg.pre_trade_gate:
            return {
                "approve": True,
                "confidence": 75,
                "reason": "Deterministic quant gate",
                "source": "fallback",
            }

        cache_key = f"{symbol}:{strategy}:{direction_label}:{round(entry, 4)}"
        now_mono = time.monotonic()
        cached = self._pretrade_cache.get(cache_key)
        if cached and (now_mono - cached[0]) < 30.0:
            return cached[1]

        top_news = [
            f"[{h.get('impact', 'LOW')}/{h.get('sentiment', 'NEUTRAL')}] {h.get('title', '')[:90]}"
            for h in (headlines or [])[:5]
        ]
        prompt = (
            "You are an institutional risk & execution quant reviewing a live trade signal.\n"
            "Reject trades that conflict with high-impact news, terrible live pair win-rate, or overextended exhaustion.\n"
            f"Signal: {symbol} {direction_label} via {strategy} | Entry={entry} SL={stop_loss} TP={take_profit} RR={rr}\n"
            f"Market Snapshot: {json.dumps(market_snapshot)}\n"
            f"Historical Live Edge: {json.dumps(edge_snapshot)}\n"
            f"Upcoming High-Impact Calendar (next 2h): {json.dumps(calendar_events)}\n"
            f"Breaking Headlines: {json.dumps(top_news)}\n"
            'Respond ONLY with JSON: {"approve": boolean, "confidence": integer_0_to_100, "reason": "concise_1_sentence"}'
        )

        verdict = self._call_gemini(prompt, use_search=True)
        if not isinstance(verdict, dict) or "approve" not in verdict:
            return {
                "approve": True,
                "confidence": 70,
                "reason": "Gemini unavailable - quant fallback",
                "source": "fallback",
            }

        result = {
            "approve": bool(verdict.get("approve", True)),
            "confidence": int(verdict.get("confidence", 70)),
            "reason": str(verdict.get("reason", "Gemini validated"))[:160],
            "source": "gemini",
        }
        self._pretrade_cache[cache_key] = (now_mono, result)
        return result

    def evaluate_open_position(
        self,
        ticket: int,
        symbol: str,
        direction_label: str,
        entry: float,
        current_price: float,
        stop_loss: float,
        take_profit: float,
        pnl_usd: float,
        pnl_r: float,
        daily_pnl: float,
        daily_target: float,
        market_snapshot: Dict[str, Any],
        headlines: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        """Monitor a profitable open position to decide HOLD vs TIGHTEN_SL vs CLOSE_PROFIT."""
        if not self.is_active or not self._cfg.position_monitor:
            return None

        now_mono = time.monotonic()
        last = self._last_pos_check.get(ticket, 0.0)
        if (now_mono - last) < self._cfg.monitor_interval_sec:
            return None
        self._last_pos_check[ticket] = now_mono

        top_news = [
            f"[{h.get('impact', 'LOW')}/{h.get('sentiment', 'NEUTRAL')}] {h.get('title', '')[:80]}"
            for h in (headlines or [])[:4]
        ]
        prompt = (
            "You are an active AI trade manager monitoring an open profitable trade in CONTINUOUS SCALPING mode.\n"
            "Mandate: Prefer locking in frequent smaller wins ($2.30 - $3.00) over holding for long risky runners.\n"
            "If floating profit is near $2.30-$3.00 or any reversal warning/stall appears, choose CLOSE_PROFIT.\n"
            f"Position #{ticket}: {symbol} {direction_label} | Entry={entry} Current={current_price} "
            f"SL={stop_loss} TP={take_profit} | FloatingPnL=${pnl_usd:.2f} ({pnl_r:.2f}R)\n"
            f"Daily Progress: Realized=${daily_pnl:.2f} / Target=${daily_target:.2f}\n"
            f"Market Snapshot: {json.dumps(market_snapshot)}\n"
            f"Headlines: {json.dumps(top_news)}\n"
            'Respond ONLY with JSON: {"action": "HOLD"|"CLOSE_PROFIT"|"TIGHTEN_SL", "confidence": integer_0_to_100, "reason": "concise_1_sentence"}'
        )

        verdict = self._call_gemini(prompt, use_search=True)
        if not isinstance(verdict, dict) or verdict.get("action") not in (
            "HOLD",
            "CLOSE_PROFIT",
            "TIGHTEN_SL",
        ):
            return None

        return {
            "action": str(verdict["action"]),
            "confidence": int(verdict.get("confidence", 70)),
            "reason": str(verdict.get("reason", ""))[:160],
            "source": "gemini",
        }

    def run_autonomous_review(
        self,
        learning_summary: Dict[str, Any],
        recent_trades: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        """Periodic self-improvement audit: inspects closed trades & session stats to refine strategy/pair focus."""
        if not self.is_active:
            return None
        prompt = (
            "You are the Chief Quant Officer auditing an automated forex/metals trading bot.\n"
            "Analyze the live session performance, pair performance, and last 15 closed trades.\n"
            "Identify any toxic pairs/hours to avoid and top pairs to prioritize without overfitting.\n"
            f"Summary: {json.dumps({'win_rate': learning_summary.get('win_rate'), 'profit_factor': learning_summary.get('profit_factor'), 'sessions': learning_summary.get('session_performance'), 'pairs': learning_summary.get('pair_performance')})}\n"
            f"Recent Trades: {json.dumps(recent_trades[-15:])}\n"
            'Respond ONLY with JSON: {"top_pairs": ["..."], "avoid_pairs": ["..."], "best_sessions": ["..."], "key_insight": "1_sentence"}'
        )
        res = self._call_gemini(prompt, timeout=8.0, use_search=True)
        return res if isinstance(res, dict) else None
