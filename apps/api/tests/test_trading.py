import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from velarbot.broker.executor import OrderExecutor
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.settings import Mt5Settings, RiskSettings, TradeManagementSettings
from velarbot.config.symbols import SymbolCatalog
from velarbot.domain.models import Signal
from velarbot.engine.trade_manager import TradeManager
from velarbot.engine.trade_monitor import TradeMonitor
from velarbot.risk.risk_manager import RiskManager
from velarbot.runtime.state_store import StateStore
from velarbot.runtime.telemetry import Telemetry
from velarbot.runtime.timing import TimingLog

from tests.fakes import FakeTradingMT5, deal

MAGIC = 20260918


def build(fake, risk_settings=None):
    tmp = Path(tempfile.mkdtemp())
    client = MT5Client(Mt5Settings(), module=fake)
    client.connected = True
    catalog = SymbolCatalog()
    risk = RiskManager(
        client,
        catalog,
        risk_settings or RiskSettings(enforce_loss_cooldown=False),
        MAGIC,
        state_dir=tmp,
    )
    risk.init_after_connect()
    tele = Telemetry(StateStore(tmp / "s.json"), TimingLog(tmp / "t.jsonl"))
    ex = OrderExecutor(client, catalog, risk, tele, Mt5Settings(), MAGIC)
    return client, catalog, risk, ex, tmp


class TradingTests(unittest.TestCase):
    def test_volume_and_order(self):
        fake = FakeTradingMT5(balance=1000.0)
        client, catalog, risk, ex, _ = build(
            fake, RiskSettings(risk_per_trade=0.05, enforce_loss_cooldown=False)
        )
        sig = Signal("EURUSD", "SMC", 1, 1.1000, 1.0950, 1.1100, "t", 2.0)
        vol, why = risk.calculate_volume("EURUSD", 1.1000, 1.0950)
        # risk $50 over (0.0050 + 0.00015 spread) = 515 ticks * $1 -> 0.09 lots
        self.assertEqual((vol, why), (0.09, "OK"))
        ticket, volume = ex.send_order(sig)
        req = fake.sent[0]
        self.assertEqual(
            (ticket, volume, req["symbol"], req["magic"], req["comment"], req["type"]),
            (777, 0.09, "EURUSD.m", MAGIC, "SMC", 0),
        )
        self.assertEqual(req["price"], 1.1001)
        self.assertEqual(risk.get_open_count(), 1)

    def test_risk_gates(self):
        client, catalog, risk, ex, _ = build(FakeTradingMT5(balance=1000.0))
        ok, _ = risk.can_open_trade("EURUSD", 1, "SMC", 1.1, 1.095)
        self.assertTrue(ok)
        ex.send_order(Signal("EURUSD", "SMC", 1, 1.1, 1.095, 1.11, "t", 2.0))
        self.assertEqual(
            risk.can_open_trade("EURUSD", 1, "SMC")[1],
            "Already have open position on EURUSD",
        )
        self.assertEqual(
            risk.can_open_trade("GBPUSD", 1, "SMC")[1], "Correlation limit"
        )
        self.assertEqual(
            risk.can_open_trade("XAUUSD", 1, "SMC", 2000, 2000.0001)[1],
            "Stop too close relative to spread",
        )
        # dormant rules stay dormant by default
        risk.register_loss("XAUUSD")
        self.assertFalse(risk.in_cooldown("XAUUSD")[0])

    def test_cooldown_when_enabled(self):
        client, catalog, risk, _, _ = build(
            FakeTradingMT5(), RiskSettings(enforce_loss_cooldown=True)
        )
        risk.register_loss("XAUUSDm")
        self.assertTrue(risk.in_cooldown("XAUUSD")[0])

    def test_break_even_then_partial(self):
        fake = FakeTradingMT5(balance=1000.0)
        client, catalog, risk, ex, _ = build(fake)
        pos = NS(
            ticket=5,
            symbol="EURUSDm",
            type=0,
            volume=0.1,
            price_open=1.1000,
            sl=1.0950,
            tp=1.1200,
            price_current=1.1051,
            magic=MAGIC,
            time=0,
            profit=0,
            swap=0,
            comment="SMC",
        )  # just over +1R
        fake.positions = [pos]
        feed = NS(latest_atr=lambda s: None)
        tm = TradeManager(client, catalog, feed, ex, TradeManagementSettings())
        actions = tm.manage_open_positions()
        self.assertEqual(actions, ["BE moved -> ticket 5"])
        self.assertAlmostEqual(
            fake.sent[0]["sl"], 1.100250, places=6
        )  # entry + 5% of risk
        pos.price_current = 1.1076  # +1.5R -> partial 50 %
        actions = tm.manage_open_positions()
        self.assertTrue(any(a.startswith("Partial 0.05") for a in actions))

    def test_close_and_monitor(self):
        fake = FakeTradingMT5()
        client, catalog, risk, ex, tmp = build(fake)
        pos = NS(
            ticket=9,
            symbol="EURUSDm",
            type=1,
            volume=0.2,
            price_open=1.1,
            sl=0,
            tp=0,
            price_current=1.1,
            magic=MAGIC,
            time=1_760_000_000,
            profit=0,
            swap=0,
            comment="",
        )
        fake.positions = [pos]
        ok, _ = ex.close_position(9)
        self.assertTrue(ok)
        self.assertEqual(
            (fake.sent[-1]["type"], fake.sent[-1]["comment"]), (0, "DashClose")
        )  # SHORT closes with BUY

        mon = TradeMonitor(client, catalog, tmp / "known.json")
        self.assertEqual(mon.check(), [])  # first pass only seeds
        fake.positions = []
        fake.deals = [
            deal(1, 9, "2026-10-12 08:00:00", 1, 0, 0.2, 1.1, comm=-1),
            deal(2, 9, "2026-10-12 09:00:00", 0, 1, 0.2, 1.099, profit=20, reason=5),
        ]
        (ev,) = mon.check()
        self.assertEqual(
            (ev.symbol, ev.direction, ev.profit, ev.reason),
            ("EURUSD", "SHORT", 19.0, "Take profit hit"),
        )


if __name__ == "__main__":
    unittest.main()
