"""Trade management P0.1: initial R from journal, partial_skipped, BE, trail."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

from velarbot.broker.executor import OrderExecutor
from velarbot.broker.market_data import MarketDataFeed
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.settings import TradeManagementSettings
from velarbot.config.symbols import SymbolCatalog

log = logging.getLogger(__name__)
BOT_MAGIC = 20260918


class TradeManager:
    def __init__(
        self,
        client: MT5Client,
        catalog: SymbolCatalog,
        feed: MarketDataFeed,
        executor: OrderExecutor,
        settings: TradeManagementSettings,
        risk: Optional[Any] = None,
        gemini_monitor: Optional[Any] = None,
        news_sentinel: Optional[Any] = None,
    ):
        self._client = client
        self._catalog = catalog
        self._feed = feed
        self._executor = executor
        self._cfg = settings
        self._risk = risk
        self._gemini_monitor = gemini_monitor
        self._news_sentinel = news_sentinel
        self.managed: Dict[int, Dict[str, Any]] = {}
        self.reversal_alerts: Dict[str, Dict[str, Any]] = {}
        self._ticket_file = getattr(
            risk, "_ticket_file", Path("var") / "ticket_initial_risk.json"
        )

    def _initial_risk(self, ticket: int, entry: float, sl: float) -> float:
        try:
            if self._ticket_file.exists():
                data = json.loads(self._ticket_file.read_text(encoding="utf-8"))
                r = data.get(str(ticket), {}).get("initial_risk")
                if r:
                    return float(r)
        except Exception:
            pass
        return abs(entry - sl) if sl else 0.0

    def _close_ticket(self, ticket: int) -> tuple[bool, str]:
        """Close an open position via OrderExecutor.close_position(ticket)."""
        res = self._executor.close_position(ticket)
        if isinstance(res, tuple):
            return bool(res[0]), str(res[1]) if len(res) > 1 else ""
        if hasattr(res, "retcode"):
            ok = res.retcode == self._client.api.TRADE_RETCODE_DONE
            return ok, str(getattr(res, "comment", res.retcode))
        return bool(res), ""

    def _m5_momentum_state(self, internal_symbol: str, direction: int) -> str:
        """Classify live M5 momentum as 'ACCELERATING', 'STALLING', or 'NEUTRAL'."""
        try:
            candles = getattr(self._feed, "candles", None)
            if candles is None:
                return "NEUTRAL"
            df = candles(internal_symbol, "M5", 30)
            if df is None or len(df) < 16:
                return "NEUTRAL"
            from velarbot.strategies.indicators import ema, rsi

            close = df["close"]
            e9 = ema(close, 9)
            r = rsi(close, 14)
            c0, c1 = float(close.iloc[-1]), float(close.iloc[-2])
            o0 = float(df["open"].iloc[-1])
            l1, h1 = float(df["low"].iloc[-2]), float(df["high"].iloc[-2])
            e9_0 = float(e9.iloc[-1])
            r0, r1 = float(r.iloc[-1]), float(r.iloc[-2])

            if direction == 1:
                if (c0 < e9_0 and c0 < o0 and c0 < l1) or (
                    r1 >= 68.0 and r0 <= r1 - 3.0
                ):
                    return "STALLING"
                if c0 > e9_0 and c0 > o0 and r0 > r1:
                    return "ACCELERATING"
            else:
                if (c0 > e9_0 and c0 > o0 and c0 > h1) or (
                    r1 <= 32.0 and r0 >= r1 + 3.0
                ):
                    return "STALLING"
                if c0 < e9_0 and c0 < o0 and r0 < r1:
                    return "ACCELERATING"
        except Exception:
            pass
        return "NEUTRAL"

    def assess_reversal(
        self, internal_symbol: str, direction: int, pnl_r: float, peak_r: float
    ) -> Dict[str, Any]:
        """Fast multi-factor reversal detector combining MFE giveback, Nison candles, EMA9 break, and RSI hook."""
        score = 0
        reasons: List[str] = []

        # 1. MFE Giveback (Peak Profit Drawback)
        if peak_r >= 0.65 and pnl_r < peak_r:
            giveback = (peak_r - pnl_r) / peak_r
            if giveback >= 0.45:
                score += 40
                reasons.append(
                    f"Gave back {giveback * 100:.0f}% from +{peak_r:.2f}R peak"
                )
            elif giveback >= 0.25:
                score += 25
                reasons.append(
                    f"Pulling back {giveback * 100:.0f}% from +{peak_r:.2f}R peak"
                )

        try:
            candles = getattr(self._feed, "candles", None)
            df = candles(internal_symbol, "M5", 30) if candles is not None else None
            if df is not None and len(df) >= 16:
                from velarbot.strategies.candlestick import detect_candle_signals
                from velarbot.strategies.indicators import ema, rsi

                close = df["close"]
                e9 = ema(close, 9)
                r = rsi(close, 14)
                c_df = detect_candle_signals(df)

                c0 = float(close.iloc[-1])
                o0 = float(df["open"].iloc[-1])
                l1, h1 = float(df["low"].iloc[-2]), float(df["high"].iloc[-2])
                e9_0 = float(e9.iloc[-1])
                r0, r1 = float(r.iloc[-1]), float(r.iloc[-2])

                if direction == 1:
                    if int(c_df["bearish_candle"].iloc[-1]) == 1:
                        score += 35
                        reasons.append("Bearish reversal candle")
                    if c0 < e9_0 and c0 < o0 and c0 < l1:
                        score += 25
                        reasons.append("EMA9 breakdown")
                    if r1 >= 68.0 and r0 <= r1 - 3.0:
                        score += 20
                        reasons.append("RSI overbought hook")
                else:
                    if int(c_df["bullish_candle"].iloc[-1]) == 1:
                        score += 35
                        reasons.append("Bullish reversal candle")
                    if c0 > e9_0 and c0 > o0 and c0 > h1:
                        score += 25
                        reasons.append("EMA9 breakout")
                    if r1 <= 32.0 and r0 >= r1 + 3.0:
                        score += 20
                        reasons.append("RSI oversold hook")
        except Exception:
            pass

        score = min(100, score)
        severity = "CRITICAL" if score >= 65 else ("WARNING" if score >= 35 else "NONE")
        return {
            "detected": severity != "NONE",
            "severity": severity,
            "score": score,
            "peak_r": round(peak_r, 2),
            "current_r": round(pnl_r, 2),
            "reason": " + ".join(reasons) if reasons else "Trend intact",
        }

    def _flatten_all_positions(self, positions, label: str) -> List[str]:
        closed_tickets = []
        total_pnl = 0.0
        for p in positions:
            t_id = getattr(p, "ticket", None)
            if t_id is None:
                continue
            p_pnl = float(getattr(p, "profit", 0.0)) + float(getattr(p, "swap", 0.0))
            ok, _ = self._close_ticket(int(t_id))
            if ok:
                closed_tickets.append(int(t_id))
                total_pnl += p_pnl
        if closed_tickets:
            self.managed = {
                t: s for t, s in self.managed.items() if t not in set(closed_tickets)
            }
            return [
                f"{label} (floating=${total_pnl:+.2f}) -> Closed ALL {len(closed_tickets)} position(s): {closed_tickets}"
            ]
        return []

    def manage_open_positions(self) -> List[str]:
        api = self._client.api
        actions: List[str] = []
        positions = self._client.positions()
        if not positions:
            return actions

        # GLOBAL GUARD 1: Instant Live Real-Time Equity Daily Target Flatten-All (closes winners & losers immediately!)
        if self._risk is not None and getattr(
            self._cfg, "auto_daily_target_close", True
        ):
            try:
                floating_total = sum(
                    float(getattr(p, "profit", 0.0)) + float(getattr(p, "swap", 0.0))
                    for p in positions
                )
                if hasattr(
                    self._risk, "check_live_equity_daily_target_reached"
                ) and self._risk.check_live_equity_daily_target_reached(
                    floating_pnl=floating_total
                ):
                    target_usd = self._risk.effective_daily_target_dollars()
                    flat_actions = self._flatten_all_positions(
                        positions,
                        f"Live Equity Daily Target Reached (+${target_usd:.2f})",
                    )
                    if flat_actions:
                        self._risk.lock_for_daily_target(
                            f"(live equity target +${target_usd:.2f} banked)"
                        )
                        return flat_actions
            except Exception as eq_err:
                log.debug("Live equity target flatten check error: %s", eq_err)

        # GLOBAL GUARD 2: Prop-Firm Intraday Equity Drawdown Guardian (flattens before 5% prop breach!)
        if self._risk is not None and getattr(
            getattr(self._risk, "_cfg", None), "enforce_daily_loss_limit", False
        ):
            try:
                dd_now = self._risk._daily_drawdown_pct()
                max_dd = float(self._risk._cfg.max_daily_loss)
                if max_dd > 0 and dd_now >= max_dd:
                    flat_actions = self._flatten_all_positions(
                        positions,
                        f"Prop-Firm Daily Drawdown Guardian ({dd_now * 100:.2f}% >= {max_dd * 100:.2f}%)",
                    )
                    self._risk.daily_locked = True
                    self._risk._persist_day()
                    if flat_actions:
                        return flat_actions
            except Exception as dd_err:
                log.debug("Prop drawdown flatten check error: %s", dd_err)

        expected_magic = getattr(self._executor, "_magic", BOT_MAGIC)
        for pos in positions:
            if getattr(pos, "magic", 0) != expected_magic:
                continue
            clean_sym_check = self._catalog.to_internal(pos.symbol)
            if clean_sym_check not in self._catalog.symbols:
                continue
            ticket = pos.ticket
            state = self.managed.setdefault(
                ticket,
                {"be_done": False, "partial_done": False, "partial_skipped": False},
            )
            entry, sl, tp, current, volume = (
                pos.price_open,
                pos.sl,
                pos.tp,
                pos.price_current,
                pos.volume,
            )
            direction = 1 if pos.type == 0 else -1
            broker_symbol = pos.symbol
            info = self._client.symbol_info(broker_symbol)
            if info is None:
                continue
            digits = info.digits
            point = getattr(info, "point", None) or 1e-5
            stops_level = getattr(info, "trade_stops_level", 0) or 0

            initial_risk = self._initial_risk(ticket, entry, sl)
            pnl_r = (
                (
                    (current - entry) / initial_risk
                    if direction == 1
                    else (entry - current) / initial_risk
                )
                if initial_risk > 0
                else 0.0
            )
            clean_sym = self._catalog.to_internal(broker_symbol)
            state["peak_r"] = max(float(state.get("peak_r", 0.0)), pnl_r)
            reversal = self.assess_reversal(
                clean_sym, direction, pnl_r, state["peak_r"]
            )
            self.reversal_alerts[str(ticket)] = reversal
            mom_state = (
                self._m5_momentum_state(clean_sym, direction)
                if (pnl_r >= 0.30 or float(getattr(pos, "profit", 0.0)) >= 1.50)
                else "NEUTRAL"
            )

            pos_profit = float(getattr(pos, "profit", 0.0))
            state["peak_usd"] = max(float(state.get("peak_usd", 0.0)), pos_profit)
            # Dynamic $1k -> $100k compounding scale: 1.0x at $1,000 equity, scales linearly as equity grows
            eq_ref = 1000.0
            if self._risk is not None:
                live_eq = float(
                    getattr(self._risk, "day_start_equity", 0.0)
                    or getattr(self._risk, "balance", 0.0)
                    or 1000.0
                )
                eq_ref = max(1000.0, live_eq)
            comp_scale = eq_ref / 1000.0

            base_pullback_arm = float(
                getattr(self._cfg, "scalp_pullback_arm_usd", 1.80)
            )
            pullback_arm = base_pullback_arm * comp_scale
            giveback_tol = 0.15 if state["peak_usd"] >= (4.50 * comp_scale) else 0.20
            usd_pullback = (
                state["peak_usd"] >= pullback_arm
                and pos_profit < state["peak_usd"]
                and ((state["peak_usd"] - pos_profit) / state["peak_usd"])
                >= giveback_tol
            )

            # -1. Optional Loss Cap (disabled in live .env so trades close cleanly on structural SL without premature pullback cuts)
            max_loss_usd = (
                float(getattr(self._cfg, "max_loss_per_trade_usd", 6.00)) * comp_scale
            )
            early_cut_r = float(getattr(self._cfg, "early_loss_cut_r", 0.0))
            if max_loss_usd > 0 and pos_profit <= -max_loss_usd:
                try:
                    ok, _ = self._close_ticket(ticket)
                    if ok:
                        actions.append(
                            f"Max Loss Cap (-${abs(pos_profit):.2f}, {pnl_r:.2f}R) -> ticket {ticket}"
                        )
                        continue
                except Exception as err:
                    log.debug("Max loss cap error: %s", err)
            elif (
                initial_risk > 0
                and early_cut_r < 0
                and pnl_r <= early_cut_r
                and reversal["severity"] == "CRITICAL"
            ):
                try:
                    ok, _ = self._close_ticket(ticket)
                    if ok:
                        actions.append(
                            f"Early Loss Shield (-${abs(pos_profit):.2f}, {pnl_r:.2f}R) -> ticket {ticket} [{reversal['reason']}]"
                        )
                        continue
                except Exception as err:
                    log.debug("Early loss shield error: %s", err)

            # 0. Continuous Rapid Scalp Banker (scales proportionally with equity from $1k -> $100k)
            if getattr(self._cfg, "scalp_profit_auto_close", True):
                scalp_min = (
                    float(getattr(self._cfg, "scalp_profit_target_usd", 1.50))
                    * comp_scale
                )
                neutral_bank = (
                    float(getattr(self._cfg, "scalp_neutral_bank_usd", 2.00))
                    * comp_scale
                )
                scalp_max = (
                    float(getattr(self._cfg, "scalp_profit_max_usd", 4.50)) * comp_scale
                )
                rev_trigger = (
                    (reversal["severity"] == "CRITICAL")
                    if base_pullback_arm >= 2.50
                    else reversal["detected"]
                )
                early_rev = (
                    rev_trigger
                    or (mom_state == "STALLING" and pos_profit >= pullback_arm)
                    or usd_pullback
                )
                should_bank = (
                    pos_profit >= scalp_max
                    or (
                        pos_profit >= neutral_bank
                        and (mom_state != "ACCELERATING" or early_rev)
                    )
                    or (pos_profit >= scalp_min and early_rev)
                )
                if should_bank:
                    try:
                        ok, close_msg = self._close_ticket(ticket)
                        if ok:
                            tag = (
                                "Scalp Reversal Bank"
                                if early_rev and pos_profit < scalp_max
                                else "Scalp Banker"
                            )
                            actions.append(
                                f"{tag} (+${pos_profit:.2f}, {pnl_r:.2f}R) -> ticket {ticket}"
                            )
                            continue
                        else:
                            log.warning(
                                "Scalp Banker close failed for %s (%s): %s",
                                clean_sym,
                                ticket,
                                close_msg,
                            )
                            actions.append(f"Scalp close failed {ticket}: {close_msg}")
                    except Exception as err:
                        log.warning("Scalp banker error on %s: %s", ticket, err)

            if initial_risk <= 0:
                continue

            # 1a. Fast Reversal Auto-Bank (CRITICAL reversal while in meaningful profit >= +0.50R & >= $2.50 * comp_scale)
            if (
                reversal["severity"] == "CRITICAL"
                and pnl_r >= 0.50
                and pos_profit >= (2.50 * comp_scale)
            ):
                try:
                    ok, _ = self._close_ticket(ticket)
                    if ok:
                        actions.append(
                            f"Reversal Auto-Bank (+${pos_profit:.2f}, {pnl_r:.2f}R) -> ticket {ticket} [{reversal['reason']}]"
                        )
                        continue
                except Exception as err:
                    log.debug("Reversal auto-bank error: %s", err)

            # 1b. Deterministic Momentum-Stall Profit Banker (+0.70R..+1.49R with >= $3.00 * comp_scale floating profit)
            if (
                0.70 <= pnl_r < 1.50
                and mom_state == "STALLING"
                and pos_profit >= (3.0 * comp_scale)
            ):
                try:
                    ok, _ = self._close_ticket(ticket)
                    if ok:
                        actions.append(
                            f"Momentum Banker (+${pos_profit:.2f}, {pnl_r:.2f}R) -> ticket {ticket}"
                        )
                        continue
                except Exception as err:
                    log.debug("Momentum banker error: %s", err)

            # 1. Dynamic Daily Target Auto-Bank
            if self._risk is not None and getattr(
                self._cfg, "auto_daily_target_close", True
            ):
                try:
                    if pos_profit >= 2.0 and pnl_r >= 1.5:
                        risk_summary = self._risk.get_risk_summary()
                        target_dollars = float(
                            risk_summary.get("daily_profit_target_dollars", 25.00)
                        )
                        today_realized = float(risk_summary.get("daily_pnl", 0.0))
                        remaining_target = target_dollars - today_realized
                        if (
                            remaining_target > 0 and pos_profit >= remaining_target
                        ) or (remaining_target <= 0 and pos_profit >= 3.0):
                            ok, _ = self._close_ticket(ticket)
                            if ok:
                                actions.append(
                                    f"Target Secured (+${pos_profit:.2f}, {pnl_r:.2f}R) -> ticket {ticket}"
                                )
                                continue
                except Exception as err:
                    log.debug("Auto-target harvest check error: %s", err)

            # 1c. Gemini AI Active Profit Monitor (evaluates at >= +0.45R if reversal warning active, else >= +0.70R)
            gm_min_r = 0.45 if reversal["detected"] else 0.70
            if (
                self._gemini_monitor is not None
                and self._gemini_monitor.is_active
                and pnl_r >= gm_min_r
            ):
                try:
                    if pos_profit > 0:
                        risk_summary = (
                            self._risk.get_risk_summary()
                            if self._risk is not None
                            else {}
                        )
                        daily_pnl = float(risk_summary.get("daily_pnl", 0.0))
                        daily_target = float(
                            risk_summary.get("daily_profit_target_dollars", 25.00)
                        )
                        headlines = (
                            self._news_sentinel.fetch_market_headlines()
                            if self._news_sentinel is not None
                            else []
                        )
                        atr_val = self._feed.latest_atr(clean_sym)
                        g_verdict = self._gemini_monitor.evaluate_open_position(
                            ticket=ticket,
                            symbol=clean_sym,
                            direction_label="LONG" if direction == 1 else "SHORT",
                            entry=entry,
                            current_price=current,
                            stop_loss=sl,
                            take_profit=tp,
                            pnl_usd=pos_profit,
                            pnl_r=pnl_r,
                            daily_pnl=daily_pnl,
                            daily_target=daily_target,
                            market_snapshot={
                                "atr": atr_val,
                                "reversal_alert": reversal,
                            },
                            headlines=headlines,
                        )
                        if g_verdict and g_verdict.get("confidence", 0) >= 75:
                            action = g_verdict.get("action")
                            if action == "CLOSE_PROFIT":
                                ok, _ = self._close_ticket(ticket)
                                if ok:
                                    actions.append(
                                        f"Gemini AI Banked (+${pos_profit:.2f}, {pnl_r:.2f}R) -> ticket {ticket} ({g_verdict.get('reason', '')})"
                                    )
                                    continue
                            elif action == "TIGHTEN_SL":
                                lock_r = max(0.25, pnl_r * 0.50)
                                lock_sl = (
                                    entry + (lock_r * initial_risk)
                                    if direction == 1
                                    else entry - (lock_r * initial_risk)
                                )
                                favorable = (direction == 1 and lock_sl > sl) or (
                                    direction == -1 and (sl == 0 or lock_sl < sl)
                                )
                                if favorable:
                                    res = self._executor.modify_sltp(
                                        ticket,
                                        broker_symbol,
                                        round(lock_sl, digits),
                                        tp,
                                    )
                                    if res and res.retcode == api.TRADE_RETCODE_DONE:
                                        actions.append(
                                            f"Gemini AI Tightened SL (+{lock_r:.2f}R) -> ticket {ticket}"
                                        )
                except Exception as gm_err:
                    log.debug("Gemini position monitor error: %s", gm_err)
            buffer = initial_risk * self._cfg.be_buffer_fraction
            be_sl = entry + buffer if direction == 1 else entry - buffer

            if not state["be_done"]:
                if direction == 1 and sl >= be_sl:
                    state["be_done"] = True
                elif direction == -1 and sl > 0 and sl <= be_sl:
                    state["be_done"] = True

            # 2a. Risk-Reduction Guard at +0.75R..+0.99R: cuts max remaining risk by 65% (-0.35R) without choking at breakeven
            if (
                not state.get("risk_reduced")
                and not state["be_done"]
                and 0.75 <= pnl_r < self._cfg.be_trigger_r
            ):
                guard_sl = (
                    entry - (0.35 * initial_risk)
                    if direction == 1
                    else entry + (0.35 * initial_risk)
                )
                favorable = (direction == 1 and (sl == 0 or guard_sl > sl)) or (
                    direction == -1 and (sl == 0 or guard_sl < sl)
                )
                if favorable:
                    result = self._executor.modify_sltp(
                        ticket, broker_symbol, round(guard_sl, digits), tp
                    )
                    if result and result.retcode == api.TRADE_RETCODE_DONE:
                        state["risk_reduced"] = True
                        sl = guard_sl
                        actions.append(f"Risk Guard (-0.35R) -> ticket {ticket}")

            # 2b. Breakeven Move at +1.00R (entry + buffer)
            if not state["be_done"] and pnl_r >= self._cfg.be_trigger_r:
                new_sl = be_sl
                favorable = (direction == 1 and (sl == 0 or new_sl > sl)) or (
                    direction == -1 and (sl == 0 or new_sl < sl)
                )
                if favorable:
                    result = self._executor.modify_sltp(
                        ticket, broker_symbol, round(new_sl, digits), tp
                    )
                    if result and result.retcode == api.TRADE_RETCODE_DONE:
                        state["be_done"] = True
                        sl = new_sl
                        actions.append(f"BE moved -> ticket {ticket}")
                    else:
                        actions.append(
                            f"BE failed {ticket}: {getattr(result, 'comment', result)}"
                        )

            # 3. 5-Tier Dynamic Profit-Cupping Ratchet Ladder:
            # - At +1.35R: Cups +0.65R profit (0.70R breathing room)
            # - At +1.75R: Cups +1.15R profit (0.60R breathing room)
            # - At +2.25R: Cups +1.70R profit (0.55R breathing room)
            current_tier = state.get(
                "locked_tier", 1 if state.get("locked_done") else 0
            )
            target_lock_r = 0.0
            new_tier = 0

            if pnl_r >= 2.25:
                target_lock_r = 1.70
                new_tier = 3
            elif pnl_r >= 1.75:
                target_lock_r = 1.15
                new_tier = 2
            elif pnl_r >= 1.35:
                target_lock_r = 0.65
                new_tier = 1

            if new_tier > current_tier and target_lock_r > 0:
                lock_sl = (
                    entry + (target_lock_r * initial_risk)
                    if direction == 1
                    else entry - (target_lock_r * initial_risk)
                )
                exp_tp = getattr(self._cfg, "tp_expansion_r", 3.0)
                expanded_tp = (
                    entry + (exp_tp * initial_risk)
                    if direction == 1
                    else entry - (exp_tp * initial_risk)
                )
                current_tp = tp if (tp and tp > 0) else expanded_tp
                favorable = (direction == 1 and lock_sl > sl) or (
                    direction == -1 and (sl == 0 or lock_sl < sl)
                )
                if favorable:
                    result = self._executor.modify_sltp(
                        ticket,
                        broker_symbol,
                        round(lock_sl, digits),
                        round(current_tp, digits),
                    )
                    if result and result.retcode == api.TRADE_RETCODE_DONE:
                        state["locked_tier"] = new_tier
                        state["locked_done"] = True
                        actions.append(
                            f"Profit Ratchet Tier {new_tier} (+{target_lock_r:.2f}R guaranteed) -> ticket {ticket}"
                        )

            if (
                not state["partial_done"]
                and not state["partial_skipped"]
                and pnl_r >= self._cfg.partial_close_r
            ):
                step = float(info.volume_step) if info.volume_step > 0 else 0.01
                vmin = float(info.volume_min) if info.volume_min > 0 else 0.01
                close_vol = round(
                    int((volume * self._cfg.partial_pct) / step) * step, 8
                )
                if close_vol < vmin or close_vol >= volume:
                    state["partial_skipped"] = True
                    actions.append(f"Partial skipped ticket {ticket}")
                else:
                    tick = self._client.tick(broker_symbol)
                    if tick is not None:
                        price = tick.bid if direction == 1 else tick.ask
                        result = self._executor.close_partial(
                            ticket, broker_symbol, direction == 1, close_vol, price
                        )
                        if result and result.retcode == api.TRADE_RETCODE_DONE:
                            state["partial_done"] = True
                            actions.append(f"Partial {close_vol} -> ticket {ticket}")

            can_trail = state["be_done"]
            if getattr(self._cfg, "trail_after_partial", True):
                can_trail = can_trail and (
                    state["partial_done"] or state["partial_skipped"]
                )
            if can_trail:
                atr = self._feed.latest_atr(clean_sym)
                if atr and atr > 0:
                    # Momentum-adaptive trail: tighten to 0.85x ATR when stalling, widen to 1.6x ATR when accelerating
                    atr_mult = (
                        0.85
                        if mom_state == "STALLING"
                        else (
                            1.60
                            if mom_state == "ACCELERATING"
                            else self._cfg.trail_atr_mult
                        )
                    )
                    trail = atr * atr_mult
                    min_step = atr * getattr(self._cfg, "min_trail_atr_frac", 0.1)
                    min_dist = max(stops_level * point, min_step)
                    if direction == 1:
                        new_sl = current - trail
                        if (sl == 0 or new_sl >= sl + min_step) and (
                            current - new_sl
                        ) >= min_dist:
                            result = self._executor.modify_sltp(
                                ticket, broker_symbol, round(new_sl, digits), tp
                            )
                            if result and result.retcode == api.TRADE_RETCODE_DONE:
                                actions.append(
                                    f"Trail SL -> {new_sl:.5f} ticket {ticket}"
                                )
                    else:
                        new_sl = current + trail
                        if (sl == 0 or new_sl <= sl - min_step) and (
                            new_sl - current
                        ) >= min_dist:
                            result = self._executor.modify_sltp(
                                ticket, broker_symbol, round(new_sl, digits), tp
                            )
                            if result and result.retcode == api.TRADE_RETCODE_DONE:
                                actions.append(
                                    f"Trail SL -> {new_sl:.5f} ticket {ticket}"
                                )

        open_tickets = {p.ticket for p in positions}
        self.managed = {t: s for t, s in self.managed.items() if t in open_tickets}
        self.reversal_alerts = {
            t: a for t, a in self.reversal_alerts.items() if int(t) in open_tickets
        }
        return actions
