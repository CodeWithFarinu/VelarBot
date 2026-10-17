import unittest

import numpy as np
import pandas as pd

from velarbot.strategies.base import StrategyContext
from velarbot.strategies.registry import StrategyRegistry
from velarbot.strategies.take_profit import calculate_stepped_tp


def candles(n, freq, seed):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2026-10-01", periods=n, freq=freq)
    close = 1.1 + np.cumsum(rng.normal(0, 0.0006, n))
    op = np.r_[close[0], close[:-1]]
    return pd.DataFrame({"open": op, "high": np.maximum(op, close) + rng.random(n) * 4e-4,
                         "low": np.minimum(op, close) - rng.random(n) * 4e-4, "close": close,
                         "volume": 1}, index=idx)


class StrategyTests(unittest.TestCase):
    def test_registry_discovers_all_three_once(self):
        reg = StrategyRegistry(StrategyContext(0.25, tuple(range(24))))
        self.assertEqual(sorted(reg.names()), ["Breakout", "SMC", "TrendFollowing"])
        self.assertIs(reg.get("SMC"), reg.get("SMC"))

    def test_output_contract(self):
        reg = StrategyRegistry(StrategyContext(0.25, tuple(range(24))))
        h1, m15, m5 = candles(200, "1h", 1), candles(300, "15min", 2), candles(400, "5min", 3)
        for _, strat in reg.items():
            out = strat.generate_signals_mtf(h1, m15, m5)
            self.assertTrue({"signal", "entry_price", "stop_loss", "take_profit"} <= set(out.columns))
            self.assertEqual(len(out), len(m5))

    def test_stepped_tp(self):
        self.assertAlmostEqual(calculate_stepped_tp(100, 99, 105, 1), 104.0)    # real RR 5 -> capped at 4R
        self.assertAlmostEqual(calculate_stepped_tp(100, 99, 101, 1), 101.0)    # structure closer than 2R -> structure
        self.assertAlmostEqual(calculate_stepped_tp(100, 101, 95, -1), 96.0)


if __name__ == "__main__":
    unittest.main()
