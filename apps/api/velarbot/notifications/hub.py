"""NotificationHub - one object that fans every event out to Telegram AND web push."""

from __future__ import annotations

import html
import threading
from datetime import datetime
from typing import Optional

from velarbot.domain.models import CloseEvent
from velarbot.notifications.telegram import TelegramClient
from velarbot.notifications.webpush import PushService


class NotificationHub:
    def __init__(self, telegram: TelegramClient, push: PushService, app_name: str):
        self._tg = telegram
        self._push = push
        self._app = app_name

    # ---- primitives
    def telegram(self, message: str) -> bool:
        return self._tg.send(message)

    def push(self, title: str, body: str, tag: str = "velarbot") -> None:
        try:
            self._push.send_async(title, body, tag=tag)
        except Exception:
            pass

    # ---- bot events
    def bot_started(self) -> None:
        self.telegram(
            f"<b>BOT STARTED</b>\n--------------------\n{self._app} is now active.\n"
            f"Time: {datetime.now():%Y-%m-%d %H:%M:%S}\nStatus: Scanning markets..."
        )
        self.push(
            f"{self._app} started",
            "Connected to MT5 and scanning markets.",
            "bot-start",
        )

    def trade_opened(
        self, symbol, strategy, direction, volume, entry, sl, tp, rr
    ) -> None:
        self.telegram(
            f"<b>NEW TRADE</b>\n--------------------\nSymbol: <b>{symbol}</b>\nStrategy: {strategy}\n"
            f"Direction: {direction}\nVolume: {volume}\nEntry: {entry}\nSL: {sl}\nTP: {tp}\nRR: {rr}\n"
            f"Time: {datetime.now():%Y-%m-%d %H:%M}"
        )
        self.push(
            f"Trade opened: {direction} {symbol}",
            f"{strategy} | vol {volume} | entry {entry} | SL {sl} | TP {tp} | RR {rr}",
            f"open-{symbol}",
        )

    def trade_closed(self, ev: CloseEvent) -> None:
        """Fired for every closed position: SL, TP, manual, dashboard, bot, stop-out."""
        p = ev.profit
        if p is None:
            result, pl = "CLOSED", "n/a"
        elif p > 0:
            result, pl = "WIN", f"{p:+.2f}"
        elif p < 0:
            result, pl = "LOSS", f"{p:+.2f}"
        else:
            result, pl = "BREAKEVEN", "0.00"
        exit_txt = "n/a" if ev.exit_price is None else ev.exit_price
        self.telegram(
            f"<b>TRADE CLOSED - {result}</b>\n--------------------\nSymbol: <b>{ev.symbol}</b>\n"
            f"Direction: {ev.direction}\nVolume: {ev.volume}\nEntry: {ev.entry}\nExit: {exit_txt}\n"
            f"Reason: {ev.reason}\nNet P/L: <b>${pl}</b>\nTicket: {ev.ticket}\nTime: {datetime.now():%Y-%m-%d %H:%M}"
        )
        self.push(
            f"{result} {ev.symbol} {pl}",
            f"{ev.reason} | {ev.direction} {ev.volume} lots | {ev.entry} -> {exit_txt}",
            f"close-{ev.ticket}",
        )

    def connection_restored(self, seconds: float) -> None:
        self.telegram(
            f"<b>CONNECTION RESTORED</b>\nWas down ~{seconds:.0f}s. Resumed immediately."
        )

    def drawdown_limit_hit(self, limit_pct: float) -> None:
        self.telegram(
            f"<b>DRAWDOWN LIMIT HIT</b>\nBot auto-paused. Peak equity drawdown exceeded {limit_pct}%."
        )
        self.push(
            f"{self._app}: drawdown limit hit",
            f"Auto-paused. Drawdown exceeded {limit_pct}%.",
            "drawdown",
        )

    # ---- supervisor events (never block the caller)
    def supervisor(self, msg: str) -> None:
        threading.Thread(
            target=self._tg.send, args=(f"<b>SUPERVISOR</b>\n{msg}",), daemon=True
        ).start()
        self.push(f"{self._app} supervisor", msg, "supervisor")

    def announce(self, title: str, body: str, tag: str) -> None:
        """Telegram + push for user-triggered actions (start / stop / restart / pause / resume)."""
        threading.Thread(
            target=self._tg.send,
            args=(f"<b>{html.escape(title)}</b>\n{html.escape(body)}",),
            daemon=True,
        ).start()
        self.push(title, body, tag)

    def report(self, text: str) -> None:
        self.telegram(text)
