import os
import tempfile
import unittest
from datetime import datetime
from types import SimpleNamespace as NS

from tests.fakes import FakeMT5
from tests.test_analytics import MAGIC, make_deals

HDR = {"X-Requested-With": "dash"}


class FakeSupervisor:
    started_at, restarts = None, 0

    def running(self):
        return False

    def do(self, action):
        return (
            f"did {action}"
            if action in ("start", "stop", "restart", "pause", "resume")
            else None
        )


def build_app(password=""):
    tmp = tempfile.mkdtemp()
    os.environ.update(VELARBOT_DATA_DIR=tmp, API_KEYS="k1", DASH_PASSWORD=password)
    from velarbot.broker.mt5_client import MT5Client
    from velarbot.config.settings import load_settings
    from velarbot.container import ServiceContainer
    from velarbot.web.app import create_app

    c = ServiceContainer(load_settings())
    pos = NS(
        ticket=4,
        magic=MAGIC,
        symbol="EURUSDm",
        type=0,
        volume=0.1,
        price_open=1.1,
        price_current=1.101,
        sl=1.09,
        tp=1.12,
        profit=10.0,
        swap=0,
        comment="Breakout",
        time=1_760_000_000,
    )
    c.__dict__["mt5"] = MT5Client(
        c.settings.mt5, module=FakeMT5(make_deals(), positions=[pos], balance=1088.0)
    )
    c.history_provider.broker_now = lambda: datetime(2026, 10, 17, 12, 0, 0)
    return create_app(c, FakeSupervisor()).test_client()


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = build_app()

    def test_pages_and_pwa(self):
        for path, needle in (
            ("/", b"VelarBot"),
            ("/analytics", b"Filters"),
            ("/manifest.json", b"standalone"),
            ("/sw.js", b"showNotification"),
            ("/static/js/pages/overview.js", b"initShell"),
            ("/static/icons/icon-192.png", b"\x89PNG"),
        ):
            r = self.c.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertIn(needle, r.data, path)

    def test_state(self):
        d = self.c.get("/api/state").get_json()
        self.assertEqual(len(d["positions"]), 1)
        self.assertEqual(d["positions"][0]["symbol"], "EURUSD")
        self.assertEqual(d["pnl"]["trades"], 3)
        self.assertIn("history", d)
        self.assertNotIn("history", self.c.get("/api/state?lite=1").get_json())

    def test_analytics_endpoints(self):
        r = self.c.get("/api/analytics/report?preset=all&symbol=EURUSD").get_json()
        self.assertEqual(r["summary"]["trades"], 1)
        self.assertEqual(r["filters"]["symbol"], ["EURUSD"])
        t = self.c.get(
            "/api/analytics/trades?preset=all&sort=net&order=asc&page_size=2"
        ).get_json()
        self.assertEqual((t["total"], len(t["items"])), (3, 2))
        self.assertEqual(
            self.c.get("/api/analytics/report?direction=UP").status_code, 400
        )

    def test_api_v1(self):
        self.assertEqual(self.c.get("/api/v1/health").status_code, 200)
        self.assertEqual(self.c.get("/api/v1/metrics").status_code, 401)
        r = self.c.get("/api/v1/metrics?preset=all", headers={"X-API-Key": "k1"})
        self.assertEqual(r.get_json()["summary"]["trades"], 3)

    def test_actions_and_csrf(self):
        self.assertEqual(
            self.c.post("/api/pause").status_code, 403
        )  # missing CSRF header
        self.assertEqual(
            self.c.post("/api/pause", headers=HDR).get_json()["msg"], "did pause"
        )
        self.assertEqual(self.c.post("/api/bogus", headers=HDR).status_code, 404)

    def test_quant_and_learning_endpoints(self):
        self.assertEqual(self.c.get("/api/sessions").status_code, 200)
        self.assertEqual(self.c.get("/api/risk/summary").status_code, 200)
        self.assertEqual(self.c.get("/api/learning/insights").status_code, 200)
        self.assertEqual(self.c.get("/api/scanner/radar").status_code, 200)
        # Backtest run with CSRF
        bt = self.c.post(
            "/api/backtest/run",
            json={"symbol": "EURUSD", "strategy": "TrendFollowing"},
            headers=HDR,
        )
        self.assertEqual(bt.status_code, 200)
        # Export audit report
        exp = self.c.get("/api/backtest/export")
        self.assertEqual(exp.status_code, 200)
        self.assertIn(b"VELARBOT INSTITUTIONAL STRATEGY AUDIT REPORT", exp.data)
        # Master combinatorial optimization & export
        mo = self.c.post(
            "/api/backtest/matrix-optimization",
            json={"symbols": ["EURUSD"], "historical_ranges": [14]},
            headers=HDR,
        )
        self.assertEqual(mo.status_code, 200)
        mo_json = mo.get_json()
        self.assertIn("best_configuration", mo_json)
        exp_m = self.c.get("/api/backtest/export-master")
        self.assertEqual(exp_m.status_code, 200)
        self.assertIn(b"VELARBOT MASTER QUANTITATIVE OPTIMIZATION", exp_m.data)

    def test_prop_firm_and_multi_agent_endpoints(self):
        pf = self.c.get("/api/analytics/prop_firm/guardian")
        self.assertEqual(pf.status_code, 200)
        pf_data = pf.get_json()
        self.assertIn("daily_drawdown_pct", pf_data)
        self.assertIn("max_daily_limit_pct", pf_data)
        self.assertIn("phase1_target_amount", pf_data)
        self.assertEqual(pf_data["max_daily_limit_pct"], 4.0)

        ma = self.c.get("/api/analytics/multi_agent/consensus")
        self.assertEqual(ma.status_code, 200)
        ma_data = ma.get_json()
        self.assertIn("agents_evaluations", ma_data)
        self.assertTrue(len(ma_data["agents_evaluations"]) > 0)
        first = ma_data["agents_evaluations"][0]
        self.assertIn("conviction", first)
        self.assertIn("alpha_factors", first)


class AuthTests(unittest.TestCase):
    def test_password_protection(self):
        c = build_app("secret")
        self.assertEqual(c.get("/api/state").status_code, 401)
        self.assertIn(b"Authenticate", c.get("/").data)
        self.assertEqual(
            c.get("/api/v1/health").status_code, 200
        )  # v1 uses API keys, not the session
        self.assertEqual(
            c.post("/login", json={"password": "nope"}, headers=HDR).status_code, 401
        )
        self.assertEqual(
            c.post("/login", json={"password": "secret"}, headers=HDR).status_code, 200
        )
        self.assertEqual(c.get("/api/state").status_code, 200)
