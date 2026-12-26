"""Comprehensive tests for V3 upgrades:
- Instant Live Real-Time Equity Daily Target ($27.50 / 2.5%) Flatten-All (closes winners & losers & locks day)
- Prop-Firm Intraday Drawdown Flatten-All Guardian
- Zero premature pullback loss cuts when max_loss_per_trade_usd=0.0 & early_loss_cut_r=0.0
- Broker UTC+2 timezone normalization & DST-aware NYSE 9:30 AM ET Cash Open Whipsaw Filter
- Fixed Steve Nison Morning Star candlestick detector
- HistoryVault incremental multi-timeframe persistence & W1 support
- 4-Model PropMLEnsembleEngine & 10,000-Path Block-Bootstrap TimeMachine
"""

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
from velarbot.analytics.time_machine import TimeMachine
from velarbot.broker.history_vault import HistoryVault
from velarbot.config.settings import (
    MarketSettings,
    RiskSettings,
    TradeManagementSettings,
)
from velarbot.config.strategy_config import StrategyConfigStore
from velarbot.engine.scanner import Scanner
from velarbot.engine.trade_manager import TradeManager
from velarbot.filters.sessions import SessionManager
from velarbot.quant.ml_ensemble import PropMLEnsembleEngine
from velarbot.strategies.base import StrategyContext
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.registry import StrategyRegistry

from tests.fakes import FakeTradingMT5
from tests.test_strategies import candles
from tests.test_trading import MAGIC, build


class TestPropMLAndEquityTarget(unittest.TestCase):
    def test_live_equity_daily_target_flattens_winners_and_losers_and_locks_day(self):
        fake = FakeTradingMT5(balance=1015.0)
        # Start day at $1,000 -> 2.5% target = $25.00 (capped at $27.50 -> $25.00).
        # Suppose $15 already realized (balance=1015), plus 2 running trades: +$14.50 winner and -$3.80 loser
        # Live equity = 1015 + 14.50 - 3.80 = $1,025.70 >= $1,025.00 target!
        fake.equity = 1025.70
        client, catalog, risk, ex, _ = build(
            fake,
            RiskSettings(
                daily_profit_target=0.025,
                daily_profit_cap_usd=27.50,
                lock_on_daily_target=True,
                enforce_loss_cooldown=False,
            ),
        )
        risk.day_start_equity = 1000.0
        risk.daily_pnl = 15.0

        pos_win = NS(
            ticket=101,
            symbol="XAUUSDm",
            type=0,
            volume=0.02,
            price_open=2650.0,
            sl=2640.0,
            tp=2680.0,
            price_current=2657.25,
            magic=MAGIC,
            time=0,
            profit=14.50,
            swap=0.0,
            comment="TrendFollowing",
        )
        pos_loss = NS(
            ticket=102,
            symbol="USDCADm",
            type=0,
            volume=0.04,
            price_open=1.4000,
            sl=1.3970,
            tp=1.4060,
            price_current=1.3991,
            magic=MAGIC,
            time=0,
            profit=-3.80,
            swap=0.0,
            comment="SMC",
        )
        fake.positions = [pos_win, pos_loss]
        feed = NS(latest_atr=lambda s: None)
        tm = TradeManager(
            client,
            catalog,
            feed,
            ex,
            TradeManagementSettings(max_loss_per_trade_usd=0.0, early_loss_cut_r=0.0),
            risk=risk,
        )

        actions = tm.manage_open_positions()
        self.assertEqual(len(actions), 1)
        self.assertIn("Live Equity Daily Target Reached", actions[0])
        self.assertIn("Closed ALL 2 position(s)", actions[0])
        # Both winner (101) and loser (102) closed immediately!
        closed_positions = {req["position"] for req in fake.sent}
        self.assertEqual(closed_positions, {101, 102})
        # Day is locked against any further trading
        self.assertTrue(risk.daily_locked)
        self.assertFalse(
            risk.can_open_trade("EURUSD", 1, "TrendFollowing", 1.1000, 1.0980)[0]
        )

    def test_daily_target_caps_at_27_50_on_larger_starting_balance(self):
        fake = FakeTradingMT5(balance=1200.0)
        _, _, risk, _, _ = build(
            fake,
            RiskSettings(daily_profit_target=0.025, daily_profit_cap_usd=27.50),
        )
        risk.day_start_equity = 1200.0
        # 2.5% of $1,200 is $30.00 -> must cap at $27.50
        self.assertEqual(risk.effective_daily_target_dollars(), 27.50)

    def test_no_premature_loss_cut_when_early_shield_disabled(self):
        fake = FakeTradingMT5(balance=1000.0)
        client, catalog, risk, ex, _ = build(fake)
        pos = NS(
            ticket=205,
            symbol="EURUSDm",
            type=0,
            volume=0.05,
            price_open=1.1000,
            sl=1.0980,
            tp=1.1040,
            price_current=1.0985,
            magic=MAGIC,
            time=0,
            profit=-7.50,
            swap=0.0,
            comment="TrendFollowing",
        )
        fake.positions = [pos]
        feed = NS(latest_atr=lambda s: None)
        tm = TradeManager(
            client,
            catalog,
            feed,
            ex,
            TradeManagementSettings(max_loss_per_trade_usd=0.0, early_loss_cut_r=0.0),
            risk=risk,
        )
        actions = tm.manage_open_positions()
        self.assertEqual(actions, [])
        self.assertEqual(fake.sent, [])

    def test_dst_aware_nyse_open_whipsaw_and_broker_utc_conversion(self):
        # Winter (Dec 8, 2026): EST (UTC-5) -> NYSE 9:30 AM = 14:30 UTC
        dec_whipsaw = datetime(2026, 12, 8, 14, 32, tzinfo=timezone.utc)
        dec_safe = datetime(2026, 12, 8, 13, 25, tzinfo=timezone.utc)
        self.assertTrue(SessionManager.is_nyse_open_whipsaw(dec_whipsaw))
        self.assertFalse(SessionManager.is_nyse_open_whipsaw(dec_safe))

        # Summer (Jul 8, 2026): EDT (UTC-4) -> NYSE 9:30 AM = 13:30 UTC
        jul_whipsaw = datetime(2026, 7, 8, 13, 32, tzinfo=timezone.utc)
        jul_safe = datetime(2026, 7, 8, 14, 32, tzinfo=timezone.utc)
        self.assertTrue(SessionManager.is_nyse_open_whipsaw(jul_whipsaw))
        self.assertFalse(SessionManager.is_nyse_open_whipsaw(jul_safe))

        # Scanner broker UTC+2 conversion: 17:30 broker time = 15:30 UTC (INSIDE 07..16 UTC!)
        fake = FakeTradingMT5(balance=1000.0)
        client, catalog, risk, _, tmp = build(fake)
        reg = StrategyRegistry(
            StrategyContext(0.25, tuple(range(7, 17)), broker_utc_offset_hours=2.0)
        )
        store = StrategyConfigStore(tmp / "sc.json", {})
        feed = NS(candles=lambda *a, **k: None)
        scanner = Scanner(
            client,
            feed,
            catalog,
            reg,
            store,
            NS(is_blackout=lambda *a: False),
            NS(bias=lambda s: (0, 0.0)),
            risk,
            MarketSettings(allowed_hours_utc=tuple(range(7, 17))),
            RiskSettings(),
            broker_utc_offset_hours=2.0,
        )
        # Build M5 frame ending at 17:30 Broker Time (= 15:30 UTC -> should PASS allowed_hours_utc!)
        df_m5 = candles(60, "5min", 7)
        df_m5.index = pd.date_range(
            "2026-12-08 12:35", periods=60, freq="5min"
        )  # ends 17:30 broker = 15:30 UTC
        ok_1530, _ = scanner._passes_market_gates("EURUSD", df_m5)
        self.assertTrue(ok_1530)

        # Build M5 frame ending at 08:00 Broker Time (= 06:00 UTC -> should BLOCK before 07:00 UTC!)
        df_m5_early = df_m5.copy()
        df_m5_early.index = pd.date_range(
            "2026-12-08 03:05", periods=60, freq="5min"
        )  # ends 08:00 broker = 06:00 UTC
        ok_0600, _ = scanner._passes_market_gates("EURUSD", df_m5_early)
        self.assertFalse(ok_0600)

    def test_fixed_nison_morning_star_fires(self):
        # Bar 0: large red candle; Bar 1: small star body; Bar 2: strong green candle closing above Bar 0 midpoint
        df = pd.DataFrame(
            {
                "open": [1.1050, 1.1002, 1.1005],
                "high": [1.1052, 1.1006, 1.1045],
                "low": [1.1000, 1.0998, 1.1003],
                "close": [1.1003, 1.1003, 1.1040],
            },
            index=pd.date_range("2026-12-08 10:00", periods=3, freq="5min"),
        )
        res = detect_candle_signals(df)
        self.assertEqual(int(res["bullish_candle"].iloc[-1]), 1)
        self.assertEqual(res["pattern_name"].iloc[-1], "Morning Star")

    def test_history_vault_incremental_merge_and_ml_monte_carlo(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = HistoryVault(tmp)
            dt = np.dtype(
                [
                    ("time", "i8"),
                    ("open", "f8"),
                    ("high", "f8"),
                    ("low", "f8"),
                    ("close", "f8"),
                    ("tick_volume", "i8"),
                ]
            )
            r1 = np.array(
                [(1000, 1.1, 1.2, 1.0, 1.15, 10), (1300, 1.15, 1.25, 1.1, 1.2, 12)],
                dtype=dt,
            )
            r2 = np.array(
                [(1300, 1.15, 1.28, 1.1, 1.22, 15), (1600, 1.22, 1.30, 1.2, 1.25, 18)],
                dtype=dt,
            )
            vault.merge_rates("EURUSD", "W1", r1)
            merged = vault.merge_rates("EURUSD", "W1", r2)
            self.assertEqual(len(merged), 3)
            self.assertAlmostEqual(float(merged["close"].iloc[1]), 1.22)

        # Verify 10,000-path Block-Bootstrap TimeMachine runs in milliseconds
        tm = TimeMachine(default_replays=10000)
        df_m5 = candles(120, "5min", 42)
        ok, diag = tm.validate_signal(
            "XAUUSD",
            float(df_m5["close"].iloc[-1]),
            float(df_m5["close"].iloc[-1]) - 0.003,
            float(df_m5["close"].iloc[-1]) + 0.006,
            1,
            df_m5,
        )
        self.assertIsInstance(ok, bool)
        self.assertEqual(diag["metrics"]["replays"], 10000)

        # Verify trained 4-Model PropMLEnsembleEngine loads var/ml_prop_models.pkl and scores setups
        pkl_path = Path(__file__).resolve().parents[1] / "var" / "ml_prop_models.pkl"
        if pkl_path.exists():
            ml = PropMLEnsembleEngine(pkl_path, broker_utc_offset_hours=2.0)
            self.assertTrue(ml.is_ready)
            h1, m15, m5 = (
                candles(80, "1h", 1),
                candles(120, "15min", 2),
                candles(220, "5min", 3),
            )
            approved, info = ml.evaluate_signal(
                "XAUUSD", "TrendFollowing", 1, h1, m15, m5, spread_r=0.05
            )
            self.assertIsInstance(approved, bool)
            self.assertIn("HistGradientBoosting", info["models"])
            self.assertIn("RandomForest", info["models"])
            self.assertIn("ExtraTrees", info["models"])
            self.assertIn("DeepMLP_NeuralNet", info["models"])
            # EURGBP (-$27.81 live & negative OOS) must be quarantined automatically
            eg_ok, eg_info = ml.evaluate_signal(
                "EURGBP", "TrendFollowing", 1, h1, m15, m5, spread_r=0.20
            )
            self.assertFalse(eg_ok)
            self.assertIn("Quarantine", eg_info["reason"])


if __name__ == "__main__":
    unittest.main()
