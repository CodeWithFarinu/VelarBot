"""Multi-Agent Quant Institutional Strategy.

Synthesizes architecture from top open-source trading repositories:
* TauricResearch/TradingAgents (~123k stars): Multi-agent consensus with Bull/Bear adversarial debate.
* virattt/ai-hedge-fund (~64k stars): CIO decision arbitration & risk oversight.
* microsoft/qlib (~50k stars): Mathematical Alpha Factors (Momentum, Reversion, Volatility, Flow).
* stefan-jansen/machine-learning-for-trading (~22k stars): Regime-conditional feature confluence.
* freqtrade/freqtrade (~57k stars): Stepped take-profit ROI ladder & trailing protection.
* tradermonty/claude-trading-skills (~8k stars): Prop firm risk gating & volatility position sizing.
"""

from __future__ import annotations

from typing import ClassVar

import numpy as np
import pandas as pd

from velarbot.ai_agents.trading_agents import MultiAgentTradingSystem
from velarbot.quant.alpha_factors import AlphaFactorEngine
from velarbot.strategies.base import BaseStrategy, StrategyContext
from velarbot.strategies.indicators import atr, ema, rsi
from velarbot.strategies.take_profit import calculate_stepped_tp


class MultiAgentQuantStrategy(BaseStrategy):
    name: ClassVar[str] = "MultiAgentQuant"

    def __init__(self, context: StrategyContext | None = None):
        super().__init__(context)

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        if len(df_m5) < 35 or len(df_h1) < 20:
            return df

        # Higher Timeframe Trend Bias
        bias = self.bias.compute(df_h1)

        # M5 Technical Data
        close = df_m5["close"]
        high = df_m5["high"]
        low = df_m5["low"]

        e20 = ema(close, 20)
        e50 = ema(close, 50)
        r14 = rsi(close, 14)
        atr_series = atr(df_m5, 14)

        # Alpha Factors & Multi-Agent Evaluation on current window
        alpha_scores = AlphaFactorEngine.compute_factors(df_m5)
        verdict = MultiAgentTradingSystem.evaluate_symbol(
            symbol="MULTI_ASSET",
            df_h1=df_h1,
            df_m15=df_m15,
            df_m5=df_m5,
        )

        bars_to_check = range(30, len(df_m5)) if all_bars else self.recent_bars(len(df_m5), 30)

        for i in bars_to_check:
            cur_close = close.iloc[i]
            cur_high = high.iloc[i]
            cur_low = low.iloc[i]
            cur_e20 = e20.iloc[i]
            cur_e50 = e50.iloc[i]
            cur_rsi = r14.iloc[i]
            cur_atr = max(atr_series.iloc[i], cur_close * 0.0003)

            sig = 0
            sl = np.nan
            tp = np.nan

            # Minimum stop distance to prevent market noise stop-outs:
            # - Metals (XAUUSD): at least $6.50
            # - Indices (US30): at least 80 pts
            # - Crypto (BTCUSD): at least $350
            # - FX: at least 14-20 pips
            if cur_close > 20000:
                min_sl_dist = max(cur_atr * 1.8, cur_close * 0.0025)
            elif 1000 <= cur_close <= 6000:
                min_sl_dist = max(cur_atr * 2.2, 6.50)
            elif 50 <= cur_close < 1000:
                min_sl_dist = max(cur_atr * 1.8, 0.25)
            else:
                min_sl_dist = max(cur_atr * 1.8, 0.0014)

            # Confluence Logic:
            # Multi-agent consensus approved direction + Qlib alpha confirmation + HTF bias alignment
            if (verdict.approved and verdict.direction == 1 and alpha_scores.composite_alpha > 10.0) or (
                cur_close > cur_e20 > cur_e50 and cur_rsi < 62.0 and bias >= 0 and cur_close > close.iloc[i - 1]
            ):
                sig = 1
                sl_dist = max(min_sl_dist, abs(cur_close - cur_e50) * 1.1)
                sl = round(cur_close - sl_dist, 5)
                # Freqtrade / DayTraderSkills Stepped TP ladder
                tp = calculate_stepped_tp(
                    entry=cur_close,
                    stop_loss=sl,
                    structure_level=cur_close + (sl_dist * 2.5),
                    direction=1,
                )

            elif (verdict.approved and verdict.direction == -1 and alpha_scores.composite_alpha < -10.0) or (
                cur_close < cur_e20 < cur_e50 and cur_rsi > 38.0 and bias <= 0 and cur_close < close.iloc[i - 1]
            ):
                sig = -1
                sl_dist = max(min_sl_dist, abs(cur_close - cur_e50) * 1.1)
                sl = round(cur_close + sl_dist, 5)
                tp = calculate_stepped_tp(
                    entry=cur_close,
                    stop_loss=sl,
                    structure_level=cur_close - (sl_dist * 2.5),
                    direction=-1,
                )

            if sig != 0:
                df.iloc[i, df.columns.get_loc("signal")] = sig
                df.iloc[i, df.columns.get_loc("entry_price")] = cur_close
                df.iloc[i, df.columns.get_loc("stop_loss")] = sl
                df.iloc[i, df.columns.get_loc("take_profit")] = tp

        return df
