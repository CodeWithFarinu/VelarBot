import os
import tempfile
import unittest
from types import SimpleNamespace as NS

import numpy as np

from tests.fakes import FakeTradingMT5
from tests.test_strategies import candles


class CandleMT5(FakeTradingMT5):
    TIMEFRAME_M1, TIMEFRAME_M5, TIMEFRAME_M15, TIMEFRAME_M30 = 1, 5, 15, 30
    TIMEFRAME_H1, TIMEFRAME_H4, TIMEFRAME_D1 = 16385, 16388, 16408

    def copy_rates_from_pos(self, symbol, tf, start, count):
        freq = {5: "5min", 15: "15min", 16385: "1h"}[tf]
        df = candles(count, freq, hash((symbol, tf)) % 1000)
        out = np.zeros(
            count,
            dtype=[
                ("time", "i8"),
                ("open", "f8"),
                ("high", "f8"),
                ("low", "f8"),
                ("close", "f8"),
                ("tick_volume", "i8"),
            ],
        )
        out["time"] = df.index.astype("int64") // 10**9
        for col in ("open", "high", "low", "close"):
            out[col] = df[col].to_numpy()
        out["tick_volume"] = 1
        return out

    def terminal_info(self):
        return NS(connected=True)


class BotCycleTests(unittest.TestCase):
    def test_container_wiring_and_one_cycle(self):
        os.environ["VELARBOT_DATA_DIR"] = tempfile.mkdtemp()
        from velarbot.broker.mt5_client import MT5Client
        from velarbot.config.settings import load_settings
        from velarbot.container import ServiceContainer

        c = ServiceContainer(load_settings())
        c.__dict__["mt5"] = MT5Client(c.settings.mt5, module=CandleMT5(balance=1000.0))
        c.mt5.connected = True
        c.guard.internet_ok = staticmethod(lambda timeout=2.0: True)

        bot = c.bot
        # every shared service is the SAME object everywhere (single initialisation)
        self.assertIs(bot.risk, c.scanner._risk)
        self.assertIs(bot.risk, c.executor._risk)
        self.assertIs(bot.client, c.feed._client)
        self.assertIs(c.strategies, c.scanner._strategies)

        self.assertTrue(bot._run_cycle())
        stages = c.state.read()["stages"]
        for name in ("connection", "sync", "manage", "scan", "execute", "logs"):
            self.assertEqual(stages[name]["status"], "ok", name)
        self.assertEqual(c.state.read()["cycle"], 0)


if __name__ == "__main__":
    unittest.main()
