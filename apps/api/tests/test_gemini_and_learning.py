"""Tests for TradeLearningEngine fixes, NewsBlackoutFilter, and GeminiMonitor."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from velarbot.ai_agents.gemini_monitor import GeminiMonitor
from velarbot.analytics.trade_learning import TradeLearningEngine
from velarbot.config.settings import GeminiSettings
from velarbot.config.symbols import SymbolCatalog
from velarbot.filters.news import NewsBlackoutFilter


class TestLearningAndGemini(unittest.TestCase):
    def test_long_direction_not_corrupted_to_sell(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "learning.json"
            eng = TradeLearningEngine(db_path)
            rec_long = eng.record_closed_trade(
                ticket=1001, symbol="XAUUSD", direction="LONG", strategy="Swing",
                profit=14.50, entry_price=2650.0, close_price=2665.0, reason="Take profit hit",
            )
            rec_short = eng.record_closed_trade(
                ticket=1002, symbol="XAUUSD", direction="SHORT", strategy="SMC",
                profit=-6.50, entry_price=2665.0, close_price=2671.5, reason="Stop loss hit",
            )
            self.assertEqual(rec_long["direction"], "BUY")
            self.assertEqual(rec_long["strategy"], "Swing")
            self.assertEqual(rec_short["direction"], "SELL")
            self.assertEqual(rec_short["strategy"], "SMC")

            snap = eng.get_symbol_edge_snapshot("XAUUSD", "Swing")
            self.assertEqual(snap["live_symbol"]["trades"], 2)
            self.assertEqual(snap["live_strategy"]["trades"], 1)
            self.assertEqual(snap["live_strategy"]["win_rate"], 100.0)

    def test_gemini_monitor_graceful_fallback_without_key(self):
        gm = GeminiMonitor(GeminiSettings(api_key="", enabled=True))
        self.assertFalse(gm.is_active)
        verdict = gm.evaluate_pre_trade(
            symbol="XAUUSD", strategy="Swing", direction_label="LONG",
            entry=2650.0, stop_loss=2640.0, take_profit=2680.0, rr=3.0,
            market_snapshot={"atr": 4.2}, headlines=[], calendar_events=[], edge_snapshot={},
        )
        self.assertTrue(verdict["approve"])
        self.assertEqual(verdict["source"], "fallback")

    def test_gemini_monitor_parses_json_decision(self):
        gm = GeminiMonitor(GeminiSettings(api_key="test-key", enabled=True, monitor_interval_sec=0))
        self.assertTrue(gm.is_active)
        with patch.object(gm, "_call_gemini", return_value={"action": "CLOSE_PROFIT", "confidence": 88, "reason": "Resistance stall"}):
            res = gm.evaluate_open_position(
                ticket=99, symbol="XAUUSD", direction_label="LONG",
                entry=2650.0, current_price=2662.0, stop_loss=2650.5, take_profit=2680.0,
                pnl_usd=12.0, pnl_r=1.2, daily_pnl=2.0, daily_target=12.5,
                market_snapshot={"atr": 4.0}, headlines=[],
            )
        self.assertIsNotNone(res)
        self.assertEqual(res["action"], "CLOSE_PROFIT")
        self.assertEqual(res["confidence"], 88)

    def test_news_filter_offline_fallback(self):
        nf = NewsBlackoutFilter(SymbolCatalog(suffix="m"))
        with patch.object(nf, "_fetch_live_calendar", return_value=[]):
            events = nf.upcoming_events("XAUUSD")
            self.assertEqual(events, [])
            self.assertIsInstance(nf.is_blackout("XAUUSD"), bool)


if __name__ == "__main__":
    unittest.main()
