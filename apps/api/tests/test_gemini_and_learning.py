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
                ticket=1001,
                symbol="XAUUSD",
                direction="LONG",
                strategy="Swing",
                profit=14.50,
                entry_price=2650.0,
                close_price=2665.0,
                reason="Take profit hit",
            )
            rec_short = eng.record_closed_trade(
                ticket=1002,
                symbol="XAUUSD",
                direction="SHORT",
                strategy="SMC",
                profit=-6.50,
                entry_price=2665.0,
                close_price=2671.5,
                reason="Stop loss hit",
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
            symbol="XAUUSD",
            strategy="Swing",
            direction_label="LONG",
            entry=2650.0,
            stop_loss=2640.0,
            take_profit=2680.0,
            rr=3.0,
            market_snapshot={"atr": 4.2},
            headlines=[],
            calendar_events=[],
            edge_snapshot={},
        )
        self.assertTrue(verdict["approve"])
        self.assertEqual(verdict["source"], "fallback")

    def test_gemini_monitor_parses_json_decision(self):
        gm = GeminiMonitor(
            GeminiSettings(api_key="test-key", enabled=True, monitor_interval_sec=0)
        )
        self.assertTrue(gm.is_active)
        with patch.object(
            gm,
            "_call_gemini",
            return_value={
                "action": "CLOSE_PROFIT",
                "confidence": 88,
                "reason": "Resistance stall",
            },
        ):
            res = gm.evaluate_open_position(
                ticket=99,
                symbol="XAUUSD",
                direction_label="LONG",
                entry=2650.0,
                current_price=2662.0,
                stop_loss=2650.5,
                take_profit=2680.0,
                pnl_usd=12.0,
                pnl_r=1.2,
                daily_pnl=2.0,
                daily_target=12.5,
                market_snapshot={"atr": 4.0},
                headlines=[],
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

    def test_scalp_banker_closes_at_target_usd(self):
        from types import SimpleNamespace as NS

        from velarbot.config.settings import TradeManagementSettings
        from velarbot.engine.trade_manager import BOT_MAGIC as MAGIC
        from velarbot.engine.trade_manager import TradeManager

        from tests.fakes import FakeTradingMT5
        from tests.test_trading import build

        fake = FakeTradingMT5(balance=1000.0)
        client, catalog, risk, ex, _ = build(fake)
        pos = NS(
            ticket=77,
            symbol="EURUSDm",
            type=0,
            volume=0.1,
            price_open=1.1000,
            sl=1.0950,
            tp=1.1200,
            price_current=1.1025,
            magic=MAGIC,
            time=0,
            profit=2.55,
            swap=0,
            comment="SMC",
        )
        fake.positions = [pos]
        feed = NS(latest_atr=lambda s: None)
        tm = TradeManager(client, catalog, feed, ex, TradeManagementSettings())
        actions = tm.manage_open_positions()
        self.assertTrue(any("Scalp" in a and "+$2.55" in a for a in actions))
        self.assertEqual(len(fake.sent), 1)
        self.assertEqual(fake.sent[0]["position"], 77)

    def test_scalp_banker_closes_at_150_on_usd_pullback(self):
        from types import SimpleNamespace as NS

        from velarbot.config.settings import TradeManagementSettings
        from velarbot.engine.trade_manager import BOT_MAGIC as MAGIC
        from velarbot.engine.trade_manager import TradeManager

        from tests.fakes import FakeTradingMT5
        from tests.test_trading import build

        fake = FakeTradingMT5(balance=1000.0)
        client, catalog, risk, ex, _ = build(fake)
        pos = NS(
            ticket=78,
            symbol="EURUSDm",
            type=0,
            volume=0.1,
            price_open=1.1000,
            sl=1.0950,
            tp=1.1200,
            price_current=1.10195,
            magic=MAGIC,
            time=0,
            profit=1.95,
            swap=0,
            comment="SMC",
        )
        fake.positions = [pos]
        feed = NS(latest_atr=lambda s: None)
        tm = TradeManager(client, catalog, feed, ex, TradeManagementSettings())
        # Cycle 1: peak $1.95 (< $2.00), no pullback yet -> holds
        self.assertEqual(tm.manage_open_positions(), [])
        # Cycle 2: pulls back 20%+ to $1.55 -> Scalp Reversal Bank closes immediately
        pos.profit = 1.55
        pos.price_current = 1.10155
        actions = tm.manage_open_positions()
        self.assertTrue(any("Scalp Reversal Bank (+$1.55" in a for a in actions))
        self.assertEqual(fake.sent[0]["position"], 78)

    def test_amortized_25_pct_target_and_profit_protection(self):
        from datetime import datetime, timedelta
        from unittest.mock import patch

        from tests.fakes import FakeTradingMT5
        from tests.test_trading import build

        fake = FakeTradingMT5(balance=960.0)
        _, _, risk, _, _ = build(fake)
        risk.day_start_equity = 960.0
        # 5-trading-day compounding: 0 trading days elapsed -> expected=$1000, lag=$40 -> 5 days -> $8.00/day + $25 = $33.00
        with patch.object(
            risk, "_bot_start_info", return_value=(datetime.utcnow(), 1000.0)
        ):
            info = risk._compounded_target_info()
            self.assertEqual(info["trading_days"], 0)
            self.assertEqual(info["total_lag"], 40.0)
            self.assertEqual(info["spread_days"], 5)
            self.assertEqual(info["lag_alloc_amount"], 8.0)
            self.assertEqual(info["lag_alloc_pct"], 20.0)
            self.assertEqual(info["total_target"], 33.0)

        # Verify _count_trading_days uses 6 trading days/week (Mon -> next Mon = 6 trading days, skips Sunday)
        mon = datetime(2026, 11, 23, 10, 0)
        next_mon = datetime(2026, 11, 30, 10, 0)
        self.assertEqual(risk._count_trading_days(mon, next_mon), 6)

        # Verify excess handling: if actual balance is ahead of expected, target reduces reasonably
        with patch.object(
            risk, "_bot_start_info", return_value=(datetime.utcnow(), 1000.0)
        ):
            risk.day_start_equity = 1100.0
            fake.balance = 1100.0
            ex_info = risk._compounded_target_info()
            self.assertEqual(ex_info["total_excess"], 100.0)
            self.assertGreater(ex_info["excess_reduction_amount"], 0.0)
            self.assertLess(ex_info["total_target"], ex_info["base_today_target"])

        # Also verify get_risk_summary works cleanly without AttributeError
        summary = risk.get_risk_summary()
        self.assertIn("expected_today_target_if_on_track", summary)

    def test_max_loss_cap_closes_before_10_dollar_loss(self):
        from types import SimpleNamespace as NS

        from velarbot.config.settings import TradeManagementSettings
        from velarbot.engine.trade_manager import BOT_MAGIC as MAGIC
        from velarbot.engine.trade_manager import TradeManager

        from tests.fakes import FakeTradingMT5
        from tests.test_trading import build

        fake = FakeTradingMT5(balance=1000.0)
        client, catalog, risk, ex, _ = build(fake)
        pos = NS(
            ticket=88,
            symbol="EURUSDm",
            type=0,
            volume=0.1,
            price_open=1.1000,
            sl=1.0900,
            tp=1.1200,
            price_current=1.0938,
            magic=MAGIC,
            time=0,
            profit=-6.20,
            swap=0,
            comment="SMC",
        )
        fake.positions = [pos]
        feed = NS(latest_atr=lambda s: None)
        tm = TradeManager(client, catalog, feed, ex, TradeManagementSettings())
        actions = tm.manage_open_positions()
        self.assertTrue(any("Max Loss Cap (-$6.20" in a for a in actions))
        self.assertEqual(fake.sent[0]["position"], 88)

        # Intraday profit-preservation: peak $30 -> drops to $15 (50% giveback) -> 0.5x risk, max 2 trades
        risk.day_peak_pnl = 30.0
        risk.daily_pnl = 15.0
        scale, max_tr = risk._profit_protection_scale()
        self.assertEqual(scale, 0.50)
        self.assertEqual(max_tr, 2)


if __name__ == "__main__":
    unittest.main()
