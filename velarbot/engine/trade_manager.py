"""Trade management: break-even at +1R | partial 50 % at +1.5R | ATR trailing after break-even."""

from __future__ import annotations

from typing import Dict, List

from velarbot.broker.executor import OrderExecutor
from velarbot.broker.market_data import MarketDataFeed
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.settings import TradeManagementSettings
from velarbot.config.symbols import SymbolCatalog


class TradeManager:
    def __init__(self, client: MT5Client, catalog: SymbolCatalog, feed: MarketDataFeed,
                 executor: OrderExecutor, settings: TradeManagementSettings):
        self._client = client
        self._catalog = catalog
        self._feed = feed
        self._executor = executor
        self._cfg = settings
        self.managed: Dict[int, Dict[str, bool]] = {}  # ticket -> {be_done, partial_done}

    def manage_open_positions(self) -> List[str]:
        """Run one management pass. Returns human-readable action messages."""
        api = self._client.api
        actions: List[str] = []
        positions = self._client.positions()
        if not positions:
            return actions

        for pos in positions:
            ticket = pos.ticket
            state = self.managed.setdefault(ticket, {"be_done": False, "partial_done": False})
            entry, sl, tp, current, volume = pos.price_open, pos.sl, pos.tp, pos.price_current, pos.volume
            direction = 1 if pos.type == 0 else -1

            broker_symbol = pos.symbol
            info = self._client.symbol_info(broker_symbol)
            if info is None:  # fall back to the catalog's broker name
                broker_symbol = self._catalog.to_broker(self._catalog.to_internal(pos.symbol))
                info = self._client.symbol_info(broker_symbol)
            if info is None:
                actions.append(f"Skip ticket {ticket}: no symbol info for {pos.symbol}")
                continue
            digits = info.digits

            risk = abs(entry - sl) if sl != 0 else 0
            if risk == 0:
                continue
            pnl_r = (current - entry) / risk if direction == 1 else (entry - current) / risk

            # ----- 1. break-even -----
            if not state["be_done"] and pnl_r >= self._cfg.be_trigger_r:
                buffer = risk * self._cfg.be_buffer_fraction
                new_sl = entry + buffer if direction == 1 else entry - buffer
                result = self._executor.modify_sltp(ticket, broker_symbol, round(new_sl, digits), tp)
                if result and result.retcode == api.TRADE_RETCODE_DONE:
                    state["be_done"] = True
                    actions.append(f"BE moved -> ticket {ticket}")
                else:
                    actions.append(f"BE failed {ticket}: {getattr(result, 'comment', result)}")

            # ----- 2. partial close -----
            if not state["partial_done"] and pnl_r >= self._cfg.partial_close_r:
                close_vol = round(volume * self._cfg.partial_pct, 2)
                if 0.01 <= close_vol < volume:
                    tick = self._client.tick(broker_symbol)
                    if tick is None:
                        continue
                    price = tick.bid if direction == 1 else tick.ask
                    result = self._executor.close_partial(ticket, broker_symbol, direction == 1, close_vol, price)
                    if result and result.retcode == api.TRADE_RETCODE_DONE:
                        state["partial_done"] = True
                        actions.append(f"Partial {close_vol} -> ticket {ticket}")

            # ----- 3. trailing stop (after BE) -----
            if state["be_done"]:
                atr = self._feed.latest_atr(self._catalog.to_internal(pos.symbol))
                if atr and atr > 0:
                    trail = atr * self._cfg.trail_atr_mult
                    new_sl = current - trail if direction == 1 else current + trail
                    improves = new_sl > sl if direction == 1 else (new_sl < sl or sl == 0)
                    if improves:
                        result = self._executor.modify_sltp(ticket, broker_symbol, round(new_sl, digits), tp)
                        if result and result.retcode == api.TRADE_RETCODE_DONE:
                            actions.append(f"Trail SL -> {new_sl:.5f} ticket {ticket}")

        open_tickets = {p.ticket for p in positions}
        self.managed = {t: s for t, s in self.managed.items() if t in open_tickets}
        return actions
