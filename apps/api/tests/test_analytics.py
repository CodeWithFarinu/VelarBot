import unittest
from datetime import datetime

from velarbot.analytics.filters import TradeFilter
from velarbot.analytics.metrics import MetricsCalculator
from velarbot.analytics.service import AnalyticsService
from velarbot.broker.history import MT5HistoryProvider
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.settings import AnalyticsSettings, Mt5Settings
from velarbot.config.symbols import SymbolCatalog

from tests.fakes import NS, FakeMT5, deal

MAGIC = 20260918


def make_deals():
    d = []
    # pos 1: bot TrendFollowing long EURUSD, TP, +50 (commission -1 on entry)
    d += [
        deal(
            1,
            1,
            "2026-10-12 08:00:00",
            0,
            0,
            0.1,
            1.1000,
            comm=-1,
            comment="TrendFollowing",
        ),
        deal(2, 1, "2026-10-12 10:00:00", 1, 1, 0.1, 1.1050, profit=50, reason=5),
    ]
    # pos 2: bot SMC short GBPUSD, SL, -30
    d += [
        deal(
            3,
            2,
            "2026-10-13 09:00:00",
            1,
            0,
            0.1,
            1.3000,
            comm=-1,
            symbol="GBPUSDm",
            comment="SMC",
        ),
        deal(
            4,
            2,
            "2026-10-13 09:30:00",
            0,
            1,
            0.1,
            1.3030,
            profit=-30,
            symbol="GBPUSDm",
            reason=4,
        ),
    ]
    # pos 3: manual long XAUUSD, closed from terminal, +20
    d += [
        deal(5, 3, "2026-10-14 12:00:00", 0, 0, 0.01, 2000, symbol="XAUUSDm", magic=0),
        deal(
            6,
            3,
            "2026-10-14 13:00:00",
            1,
            1,
            0.01,
            2002,
            profit=20,
            symbol="XAUUSDm",
            magic=0,
            reason=0,
        ),
    ]
    # deposit
    d += [deal(7, 0, "2026-10-01 00:00:00", 2, 0, 0, 0, profit=1000, magic=0)]
    # pos 4: still open -> excluded
    d += [deal(8, 4, "2026-10-15 08:00:00", 0, 0, 0.1, 1.1, comment="Breakout")]
    return d


def make_service(deals=None, positions=(), orders=()):
    fake = FakeMT5(
        deals if deals is not None else make_deals(),
        orders=orders,
        positions=positions,
        balance=1088.0,
    )
    client = MT5Client(Mt5Settings(), module=fake)
    provider = MT5HistoryProvider(client, SymbolCatalog(), AnalyticsSettings(), MAGIC)
    provider.broker_now = lambda: datetime(2026, 10, 17, 12, 0, 0)
    return AnalyticsService(provider, MetricsCalculator(), cache_ttl_sec=0)


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.open_pos = NS(
            ticket=4,
            magic=MAGIC,
            symbol="EURUSDm",
            type=0,
            volume=0.1,
            price_open=1.1,
            price_current=1.1,
            sl=1.09,
            tp=1.12,
            profit=0,
            swap=0,
            comment="Breakout",
            time=0,
        )
        self.svc = make_service(positions=[self.open_pos])

    def test_trades_built_from_deals(self):
        h = self.svc.history(None, None)
        self.assertEqual([t.position_id for t in h.trades], [1, 2, 3])
        t1 = h.trades[0]
        self.assertEqual(
            (t1.symbol, t1.direction, t1.strategy, t1.exit_reason, t1.net),
            ("EURUSD", "LONG", "TrendFollowing", "TP", 49.0),
        )
        self.assertEqual(h.trades[1].exit_reason, "SL")
        self.assertEqual(
            (h.trades[2].source, h.trades[2].strategy, h.trades[2].exit_reason),
            ("manual", "manual", "Manual"),
        )
        self.assertEqual(h.net_deposits, 1000.0)
        # start balance = current - everything since window start (incl. open pos entry deal, deposit)
        self.assertEqual(h.start_balance, round(1088.0 - (49 - 31 + 20 + 1000 + 0), 2))

    def test_summary_numbers(self):
        rep = self.svc.report(self.svc.parse_filter({"preset": "all"}))
        s = rep["summary"]
        self.assertEqual((s["trades"], s["wins"], s["losses"]), (3, 2, 1))
        self.assertEqual(s["net_profit"], 38.0)  # 49 - 31 + 20
        self.assertEqual(s["gross_profit"], 69.0)
        self.assertEqual(s["gross_loss"], -31.0)
        self.assertAlmostEqual(s["profit_factor"], round(69 / 31, 2))
        self.assertEqual(s["win_rate"], round(2 / 3 * 100, 2))
        self.assertEqual(s["max_consecutive_wins"], 1)
        self.assertEqual(s["largest_loss"], -31.0)
        self.assertEqual(s["max_drawdown"], 31.0)
        self.assertEqual(s["avg_duration_sec"], round((7200 + 1800 + 3600) / 3))
        self.assertEqual(len(rep["equity"]), 3)
        self.assertEqual(rep["equity"][-1]["pnl"], 38.0)

    def test_filters(self):
        f = self.svc.parse_filter(
            {"preset": "all", "symbol": "EURUSD,GBPUSD", "outcome": "loss"}
        )
        rep = self.svc.report(f)
        self.assertEqual(rep["summary"]["trades"], 1)
        f = self.svc.parse_filter({"preset": "all", "source": "manual"})
        self.assertEqual(self.svc.report(f)["summary"]["net_profit"], 20.0)
        f = self.svc.parse_filter({"from": "2026-10-13", "to": "2026-10-13"})
        self.assertEqual(self.svc.report(f)["summary"]["trades"], 1)
        with self.assertRaises(ValueError):
            self.svc.parse_filter({"direction": "SIDEWAYS"})
        rep = self.svc.report(
            self.svc.parse_filter({"preset": "all", "strategy": "SMC"})
        )
        self.assertEqual(
            rep["options"]["strategy"], ["SMC", "TrendFollowing", "manual"]
        )

    def test_breakdowns_and_pagination(self):
        rep = self.svc.report(self.svc.parse_filter({"preset": "all"}))
        by_sym = {r["key"]: r for r in rep["breakdowns"]["symbol"]}
        self.assertEqual(by_sym["EURUSD"]["net"], 49.0)
        self.assertEqual(
            [r["key"] for r in rep["breakdowns"]["weekday"]], ["Mon", "Tue", "Wed"]
        )
        page = self.svc.trades_page(
            self.svc.parse_filter({"preset": "all"}),
            sort="net",
            order="asc",
            page_size=2,
        )
        self.assertEqual(
            (page["total"], page["pages"], page["items"][0]["net"]), (3, 2, -31.0)
        )

    def test_empty_history(self):
        svc = make_service(deals=[])
        rep = svc.report(svc.parse_filter({}))
        self.assertEqual(rep["summary"]["trades"], 0)
        self.assertEqual(rep["equity"], [])

    def test_r_multiple_and_partial_close(self):
        deals = [
            deal(1, 9, "2026-10-12 08:00:00", 0, 0, 0.2, 1.1000, comment="Breakout"),
            deal(
                2,
                9,
                "2026-10-12 09:00:00",
                1,
                1,
                0.1,
                1.1020,
                profit=20,
                comment="Partial",
            ),
            deal(3, 9, "2026-10-12 11:00:00", 1, 1, 0.1, 1.1000, profit=0, reason=4),
        ]
        order = NS(position_id=9, sl=1.0990, time_setup=1)
        svc = make_service(deals=deals, orders=[order])
        t = svc.history(None, None).trades[0]
        self.assertEqual((t.volume, t.net, t.exit_reason), (0.2, 20.0, "SL"))
        self.assertAlmostEqual(
            t.r_multiple, 1.0, places=6
        )  # avg exit 1.1010 vs entry 1.1000, risk 0.0010

    def test_streaks_and_ratios(self):
        s = MetricsCalculator._streaks([1, 1, -1, -1, -1, 1])
        self.assertEqual(s, {"max_win": 2, "max_loss": 3, "current": 1})


if __name__ == "__main__":
    unittest.main()
