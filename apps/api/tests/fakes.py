"""A tiny in-memory stand-in for the MetaTrader5 module, enough for provider/executor tests."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace as NS


def ts(s: str) -> int:
    return int(
        datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
        .replace(tzinfo=timezone.utc)
        .timestamp()
    )


def deal(
    ticket,
    pid,
    when,
    typ,
    entry,
    vol,
    price,
    profit=0.0,
    comm=0.0,
    swap=0.0,
    fee=0.0,
    symbol="EURUSDm",
    magic=20260918,
    reason=3,
    comment="",
):
    return NS(
        ticket=ticket,
        position_id=pid,
        time=ts(when),
        time_msc=ts(when) * 1000,
        type=typ,
        entry=entry,
        volume=vol,
        price=price,
        profit=profit,
        commission=comm,
        swap=swap,
        fee=fee,
        symbol=symbol,
        magic=magic,
        reason=reason,
        comment=comment,
    )


class FakeMT5:
    DEAL_ENTRY_OUT, DEAL_ENTRY_INOUT, DEAL_ENTRY_OUT_BY = 1, 2, 3
    DEAL_REASON_CLIENT, DEAL_REASON_MOBILE, DEAL_REASON_WEB = 0, 1, 2
    DEAL_REASON_EXPERT, DEAL_REASON_SL, DEAL_REASON_TP, DEAL_REASON_SO = 3, 4, 5, 6
    TIMEFRAME_M1, TIMEFRAME_M5, TIMEFRAME_M15 = 1, 5, 15
    TIMEFRAME_M30, TIMEFRAME_H1, TIMEFRAME_H4, TIMEFRAME_D1 = 30, 16385, 16388, 16408

    def __init__(self, deals=(), orders=(), positions=(), balance=1000.0):
        self.deals, self.orders, self.positions, self.balance = (
            list(deals),
            list(orders),
            list(positions),
            balance,
        )

    def initialize(self, **kw):
        return True

    def shutdown(self):
        return True

    def last_error(self):
        return (0, "ok")

    def terminal_info(self):
        return NS(connected=True)

    def account_info(self):
        return NS(
            login=1,
            balance=self.balance,
            equity=self.balance,
            margin=0,
            margin_free=self.balance,
            currency="USD",
            leverage=500,
            server="Fake",
        )

    def history_deals_get(self, *a, **kw):
        if "position" in kw:
            return tuple(d for d in self.deals if d.position_id == kw["position"])
        return tuple(self.deals)

    def history_orders_get(self, *a, **kw):
        return tuple(self.orders)

    def positions_get(self, **kw):
        return tuple(p for p in self.positions if kw.get("ticket") in (None, p.ticket))


class FakeTradingMT5(FakeMT5):
    """Adds symbol info, ticks and order_send so executor / risk / trade-manager can run."""

    TRADE_ACTION_DEAL, TRADE_ACTION_SLTP = 1, 6
    ORDER_TYPE_BUY, ORDER_TYPE_SELL = 0, 1
    ORDER_TIME_GTC, ORDER_FILLING_IOC, ORDER_FILLING_FOK, ORDER_FILLING_RETURN = (
        0,
        1,
        0,
        2,
    )
    TRADE_RETCODE_DONE = 10009

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.sent = []

    def symbol_select(self, s, e=True):
        return True

    def symbol_info(self, s):
        return NS(
            digits=5,
            point=0.00001,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            filling_mode=2,
            trade_tick_value=1.0,
            trade_tick_size=0.00001,
        )

    def symbol_info_tick(self, s):
        return NS(ask=1.1001, bid=1.1000)

    def order_send(self, req):
        self.sent.append(req)
        return NS(
            retcode=self.TRADE_RETCODE_DONE,
            order=777,
            deal=778,
            price=req.get("price", 0.0),
            comment="ok",
        )
