"""Multi-Agent Quant Institutional Strategy (Upgraded V3 - Causal & Anti-Peak-Chase).

Synthesizes architecture from top open-source trading repositories:
* TauricResearch/TradingAgents: Multi-agent consensus with Bull/Bear adversarial debate.
* virattt/ai-hedge-fund: CIO decision arbitration & risk oversight.
* microsoft/qlib: Mathematical Alpha Factors (Momentum, Reversion, Volatility, Flow).
* stefan-jansen/machine-learning-for-trading: Regime-conditional feature confluence.

Upgrades from Forensic Audit:
* Strictly enforces session mask (``self.in_session``) to prevent off-session entries.
* Uses causal shifted Higher-Timeframe bias series (zero lookahead bias in backtests).
* Eliminated unconditional green-candle impulse fallback that bought local peaks.
* Requires mandatory EMA-20 value-zone pullback (extension <= 0.85 ATR & < 78% of 20-bar range).
"""

from __future__ import annotations

from typing import ClassVar

import numpy as np
import pandas as pd

from velarbot.ai_agents.trading_agents import MultiAgentTradingSystem
from velarbot.quant.alpha_factors import AlphaFactorEngine
from velarbot.strategies.base import BaseStrategy, StrategyContext
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import adx, atr, ema, rsi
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
        n_bars = len(df_m5)
        if n_bars < 35 or len(df_h1) < 20:
            return df

        bias_arr = self.bias.compute_series(df_h1, df_m5.index)
        sess_mask = np.asarray(self.in_session(df_m5), dtype=bool)

        close = df_m5["close"].to_numpy(float)
        open_p = df_m5["open"].to_numpy(float)
        high = df_m5["high"].to_numpy(float)
        low = df_m5["low"].to_numpy(float)

        e9 = ema(df_m5["close"], 9).to_numpy(float)
        e20 = ema(df_m5["close"], 20).to_numpy(float)
        e50 = ema(df_m5["close"], 50).to_numpy(float)
        r14 = rsi(df_m5["close"], 14).to_numpy(float)
        atr_arr = atr(df_m5, 14).to_numpy(float)
        adx_arr = adx(df_m5, 14)["adx"].to_numpy(float)

        candles = detect_candle_signals(df_m5)
        bull_c = candles["bullish_candle"].to_numpy(int)
        bear_c = candles["bearish_candle"].to_numpy(int)

        live_verdict = None
        live_alpha = None
        if not all_bars:
            live_alpha = AlphaFactorEngine.compute_factors(df_m5)
            live_verdict = MultiAgentTradingSystem.evaluate_symbol(
                symbol="MULTI_ASSET",
                df_h1=df_h1,
                df_m15=df_m15,
                df_m5=df_m5,
            )

        bars_to_check = range(30, n_bars) if all_bars else self.recent_bars(n_bars, 30)

        for i in bars_to_check:
            if not sess_mask[i]:
                continue

            cur_close = close[i]
            cur_open = open_p[i]
            cur_high = high[i]
            cur_low = low[i]
            cur_e9 = e9[i]
            cur_e20 = e20[i]
            cur_e50 = e50[i]
            cur_rsi = r14[i]
            cur_atr = atr_arr[i]
            if np.isnan(cur_atr) or cur_atr <= 0:
                continue
            cur_atr = max(cur_atr, cur_close * 0.0002)
            cur_adx = adx_arr[i] if not np.isnan(adx_arr[i]) else 20.0
            if cur_adx < 19.0:
                continue

            hi20 = float(np.max(high[i - 20 : i]))
            lo20 = float(np.min(low[i - 20 : i]))
            rng20 = max(hi20 - lo20, 1e-9)
            pos20 = (cur_close - lo20) / rng20
            ext_atr = (cur_close - cur_e20) / cur_atr
            b_i = int(bias_arr[i])

            # Causal Qlib momentum + pullback confluence per bar
            roc14 = (cur_close - close[i - 14]) / (14.0 * cur_atr)
            agent_bull = (
                (
                    live_verdict.approved
                    and live_verdict.direction == 1
                    and live_alpha.composite_alpha > 12.0
                )
                if live_verdict is not None
                else (roc14 > 0.05)
            )
            agent_bear = (
                (
                    live_verdict.approved
                    and live_verdict.direction == -1
                    and live_alpha.composite_alpha < -12.0
                )
                if live_verdict is not None
                else (roc14 < -0.05)
            )

            # Mandatory Value-Zone Pullback + Candlestick Confirmation (forbids buying tops / selling bottoms)
            pullback_long = (
                cur_low <= cur_e20 * 1.0003
                or low[i - 1] <= e20[i - 1] * 1.0003
                or cur_low <= cur_e9
            )
            pullback_short = (
                cur_high >= cur_e20 * 0.9997
                or high[i - 1] >= e20[i - 1] * 0.9997
                or cur_high >= cur_e9
            )
            trigger_long = (bull_c[i] == 1) or (
                cur_close > cur_open
                and cur_close >= cur_e9
                and close[i - 1] <= open_p[i - 1]
            )
            trigger_short = (bear_c[i] == 1) or (
                cur_close < cur_open
                and cur_close <= cur_e9
                and close[i - 1] >= open_p[i - 1]
            )

            if cur_close > 20000:
                min_sl_dist = max(cur_atr * 1.8, cur_close * 0.0022)
            elif 1000 <= cur_close <= 6000:
                min_sl_dist = max(cur_atr * 2.0, 5.50)
            elif 50 <= cur_close < 1000:
                min_sl_dist = max(cur_atr * 1.8, 0.22)
            else:
                min_sl_dist = max(cur_atr * 1.8, 0.0013)

            sig = 0
            sl = np.nan
            tp = np.nan

            if (
                agent_bull
                and b_i >= 0
                and cur_e20 > cur_e50
                and cur_close > cur_e20
                and pullback_long
                and trigger_long
                and ext_atr <= 0.85
                and pos20 <= 0.78
                and 40.0 <= cur_rsi <= 64.0
            ):
                sig = 1
                swing_sl = min(cur_low, low[i - 1]) - 0.35 * cur_atr
                sl_dist = np.clip(
                    cur_close - swing_sl, min_sl_dist * 0.80, min_sl_dist * 1.35
                )
                sl = round(cur_close - float(sl_dist), 5)
                tp = calculate_stepped_tp(
                    entry=cur_close,
                    stop_loss=sl,
                    structure_level=cur_close + (float(sl_dist) * 1.85),
                    direction=1,
                )

            elif (
                agent_bear
                and b_i <= 0
                and cur_e20 < cur_e50
                and cur_close < cur_e20
                and pullback_short
                and trigger_short
                and ext_atr >= -0.85
                and pos20 >= 0.22
                and 36.0 <= cur_rsi <= 60.0
            ):
                sig = -1
                swing_sl = max(cur_high, high[i - 1]) + 0.35 * cur_atr
                sl_dist = np.clip(
                    swing_sl - cur_close, min_sl_dist * 0.80, min_sl_dist * 1.35
                )
                sl = round(cur_close + float(sl_dist), 5)
                tp = calculate_stepped_tp(
                    entry=cur_close,
                    stop_loss=sl,
                    structure_level=cur_close - (float(sl_dist) * 1.85),
                    direction=-1,
                )

            if sig != 0:
                self.write_signal(df, i, sig, cur_close, sl, tp)

        return df
