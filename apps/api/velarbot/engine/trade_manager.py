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
        self.managed: Dict[int, Dict[str, bool]] = {}
        self._ticket_file = Path("var") / "ticket_initial_risk.json"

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

    def manage_open_positions(self) -> List[str]:
        api = self._client.api
        actions: List[str] = []
        positions = self._client.positions()
        if not positions:
            return actions

        for pos in positions:
            if getattr(pos, "magic", 0) != BOT_MAGIC:
                continue
            ticket = pos.ticket
            state = self.managed.setdefault(
                ticket, {"be_done": False, "partial_done": False, "partial_skipped": False}
            )
            entry, sl, tp, current, volume = pos.price_open, pos.sl, pos.tp, pos.price_current, pos.volume
            direction = 1 if pos.type == 0 else -1
            broker_symbol = pos.symbol
            info = self._client.symbol_info(broker_symbol)
            if info is None:
                continue
            digits = info.digits
            point = getattr(info, "point", None) or 1e-5
            stops_level = getattr(info, "trade_stops_level", 0) or 0

            initial_risk = self._initial_risk(ticket, entry, sl)
            if initial_risk <= 0:
                continue

            pnl_r = (current - entry) / initial_risk if direction == 1 else (entry - current) / initial_risk

            # 1. Dynamic Daily Target Auto-Bank: If floating profit secures remaining daily target ($2.00+) AND has reached at least 1.5R, bank it!
            # Requiring pnl_r >= 1.5 prevents cutting expanding winners at 0.2R–0.4R while losers take full 1.0R losses.
            if self._risk is not None and getattr(self._cfg, "auto_daily_target_close", True):
                try:
                    pos_profit = float(getattr(pos, "profit", 0.0))
                    if pos_profit >= 2.0 and pnl_r >= 1.5:
                        risk_summary = self._risk.get_risk_summary()
                        target_dollars = float(risk_summary.get("daily_profit_target_dollars", 12.50))
                        today_realized = float(risk_summary.get("daily_pnl", 0.0))
                        remaining_target = target_dollars - today_realized
                        if (remaining_target > 0 and pos_profit >= remaining_target) or (remaining_target <= 0 and pos_profit >= 3.0):
                            tick = self._client.tick(broker_symbol)
                            if tick is not None:
                                close_price = tick.bid if direction == 1 else tick.ask
                                res = self._executor.close_position(ticket, broker_symbol, direction == 1, volume, close_price)
                                if res and res.retcode == api.TRADE_RETCODE_DONE:
                                    actions.append(f"Target Secured (+${pos_profit:.2f}, {pnl_r:.2f}R) -> ticket {ticket}")
                                    continue
                except Exception as err:
                    log.debug("Auto-target harvest check error: %s", err)

            # 1b. Gemini AI Active Profit Monitor (evaluates profitable positions >= +0.70R)
            if self._gemini_monitor is not None and self._gemini_monitor.is_active and pnl_r >= 0.70:
                try:
                    pos_profit = float(getattr(pos, "profit", 0.0))
                    if pos_profit > 0:
                        risk_summary = self._risk.get_risk_summary() if self._risk is not None else {}
                        daily_pnl = float(risk_summary.get("daily_pnl", 0.0))
                        daily_target = float(risk_summary.get("daily_profit_target_dollars", 12.50))
                        headlines = self._news_sentinel.fetch_market_headlines() if self._news_sentinel is not None else []
                        clean_sym = self._catalog.to_internal(broker_symbol)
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
                            market_snapshot={"atr": atr_val},
                            headlines=headlines,
                        )
                        if g_verdict and g_verdict.get("confidence", 0) >= 75:
                            action = g_verdict.get("action")
                            if action == "CLOSE_PROFIT":
                                tick = self._client.tick(broker_symbol)
                                if tick is not None:
                                    close_price = tick.bid if direction == 1 else tick.ask
                                    res = self._executor.close_position(ticket, broker_symbol, direction == 1, volume, close_price)
                                    if res and res.retcode == api.TRADE_RETCODE_DONE:
                                        actions.append(f"Gemini AI Banked (+${pos_profit:.2f}, {pnl_r:.2f}R) -> ticket {ticket} ({g_verdict.get('reason', '')})")
                                        continue
                            elif action == "TIGHTEN_SL":
                                lock_r = max(0.25, pnl_r * 0.50)
                                lock_sl = entry + (lock_r * initial_risk) if direction == 1 else entry - (lock_r * initial_risk)
                                favorable = (direction == 1 and lock_sl > sl) or (direction == -1 and (sl == 0 or lock_sl < sl))
                                if favorable:
                                    res = self._executor.modify_sltp(ticket, broker_symbol, round(lock_sl, digits), tp)
                                    if res and res.retcode == api.TRADE_RETCODE_DONE:
                                        actions.append(f"Gemini AI Tightened SL (+{lock_r:.2f}R) -> ticket {ticket}")
                except Exception as gm_err:
                    log.debug("Gemini position monitor error: %s", gm_err)
            buffer = initial_risk * self._cfg.be_buffer_fraction
            be_sl = entry + buffer if direction == 1 else entry - buffer

            if not state["be_done"]:
                if direction == 1 and sl >= be_sl:
                    state["be_done"] = True
                elif direction == -1 and sl > 0 and sl <= be_sl:
                    state["be_done"] = True

            # Early Breakeven Move (+0.35R, ~$3.00 profit)
            if not state["be_done"] and pnl_r >= self._cfg.be_trigger_r:
                new_sl = be_sl
                favorable = (direction == 1 and (sl == 0 or new_sl > sl)) or (
                    direction == -1 and (sl == 0 or new_sl < sl)
                )
                if favorable:
                    result = self._executor.modify_sltp(ticket, broker_symbol, round(new_sl, digits), tp)
                    if result and result.retcode == api.TRADE_RETCODE_DONE:
                        state["be_done"] = True
                        actions.append(f"BE moved -> ticket {ticket}")
                    else:
                        actions.append(f"BE failed {ticket}: {getattr(result, 'comment', result)}")

            # Stepped Profit Ratchet Ladder:
            # - At +1.00R: Break-even moved (sl = entry + buffer)
            # - At +1.50R: Locks in +0.60R guaranteed profit
            # - At +2.00R: Locks in +1.20R guaranteed profit
            # - At +2.50R: Locks in +1.80R guaranteed profit
            # Leaves 0.70R to 0.90R breathing room so normal pullbacks do not stop out the trade
            current_tier = state.get("locked_tier", 1 if state.get("locked_done") else 0)
            target_lock_r = 0.0
            new_tier = 0

            if pnl_r >= 2.50:
                target_lock_r = 1.80
                new_tier = 3
            elif pnl_r >= 2.00:
                target_lock_r = 1.20
                new_tier = 2
            elif pnl_r >= getattr(self._cfg, "lock_trigger_r", 1.50):
                target_lock_r = getattr(self._cfg, "lock_r_amount", 0.60)
                new_tier = 1

            if new_tier > current_tier and target_lock_r > 0:
                lock_sl = entry + (target_lock_r * initial_risk) if direction == 1 else entry - (target_lock_r * initial_risk)
                exp_tp = getattr(self._cfg, "tp_expansion_r", 3.0)
                expanded_tp = entry + (exp_tp * initial_risk) if direction == 1 else entry - (exp_tp * initial_risk)
                current_tp = tp if (tp and tp > 0) else expanded_tp
                favorable = (direction == 1 and lock_sl > sl) or (direction == -1 and (sl == 0 or lock_sl < sl))
                if favorable:
                    result = self._executor.modify_sltp(ticket, broker_symbol, round(lock_sl, digits), round(current_tp, digits))
                    if result and result.retcode == api.TRADE_RETCODE_DONE:
                        state["locked_tier"] = new_tier
                        state["locked_done"] = True
                        actions.append(f"Profit Ratchet Tier {new_tier} (+{target_lock_r:.2f}R guaranteed) -> ticket {ticket}")

            if not state["partial_done"] and not state["partial_skipped"] and pnl_r >= self._cfg.partial_close_r:
                step = float(info.volume_step) if info.volume_step > 0 else 0.01
                vmin = float(info.volume_min) if info.volume_min > 0 else 0.01
                close_vol = round(int((volume * self._cfg.partial_pct) / step) * step, 8)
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
                can_trail = can_trail and (state["partial_done"] or state["partial_skipped"])
            if can_trail:
                atr = self._feed.latest_atr(self._catalog.to_internal(pos.symbol))
                if atr and atr > 0:
                    trail = atr * self._cfg.trail_atr_mult
                    min_step = atr * getattr(self._cfg, "min_trail_atr_frac", 0.1)
                    min_dist = max(stops_level * point, min_step)
                    if direction == 1:
                        new_sl = current - trail
                        if (sl == 0 or new_sl >= sl + min_step) and (current - new_sl) >= min_dist:
                            result = self._executor.modify_sltp(ticket, broker_symbol, round(new_sl, digits), tp)
                            if result and result.retcode == api.TRADE_RETCODE_DONE:
                                actions.append(f"Trail SL -> {new_sl:.5f} ticket {ticket}")
                    else:
                        new_sl = current + trail
                        if (sl == 0 or new_sl <= sl - min_step) and (new_sl - current) >= min_dist:
                            result = self._executor.modify_sltp(ticket, broker_symbol, round(new_sl, digits), tp)
                            if result and result.retcode == api.TRADE_RETCODE_DONE:
                                actions.append(f"Trail SL -> {new_sl:.5f} ticket {ticket}")

        open_tickets = {p.ticket for p in positions}
        self.managed = {t: s for t, s in self.managed.items() if t in open_tickets}
        return actions
