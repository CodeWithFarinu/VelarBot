"""Telegram command listener (only accepts messages from the configured chat)."""

from __future__ import annotations

import html
import logging
import time
from typing import Callable, Dict, List, Optional

from velarbot.container import ServiceContainer
from velarbot.runtime.supervisor import Supervisor

log = logging.getLogger(__name__)

COMMANDS = [
    ("startbot", "Start the bot"),
    ("stopbot", "Stop the bot"),
    ("restartbot", "Restart the bot"),
    ("pause", "Block new entries"),
    ("resume", "Allow new entries"),
    ("status", "Bot status"),
    ("positions", "Open positions"),
    ("pnl", "Profit summary"),
    ("speed", "Execution speed"),
    ("logs", "Last log lines"),
]


def _secs(s: float) -> str:
    s = int(s)
    return f"{s // 3600}h {s % 3600 // 60}m" if s >= 3600 else f"{s // 60}m {s % 60}s"


class TelegramCommandListener:
    def __init__(self, container: ServiceContainer, supervisor: Supervisor):
        self._c = container
        self._sup = supervisor
        self._app = container.settings.app_name
        self._handlers: Dict[str, Callable[[List[str]], str]] = {
            "status": self._status,
            "positions": self._positions,
            "pnl": self._pnl,
            "speed": self._speed,
            "logs": self._logs,
        }

    @property
    def help_text(self) -> str:
        return (
            f"<b>{self._app} control</b>\n/startbot - start\n/stopbot - stop\n/restartbot - restart\n"
            "/pause - block NEW entries (management continues)\n/resume - allow new entries\n"
            "/status - bot + connection + last cycle\n/positions - open positions\n/pnl - profit summary\n"
            "/speed - execution speed\n/logs [n] - last n log lines"
        )

    def handle(self, text: str) -> str:
        parts = text.split()
        cmd = parts[0][1:].split("@")[0].lower()
        if cmd in ("startbot", "stopbot", "restartbot", "pause", "resume"):
            return self._sup.do(cmd.replace("bot", ""))
        handler = self._handlers.get(cmd)
        if handler is None:
            return self.help_text
        try:
            return handler(parts)
        except Exception as exc:  # e.g. MT5 not connected yet
            return f"Command failed: {html.escape(str(exc))}"

    # ---- handlers
    def _status(self, _parts) -> str:
        st = self._c.state.read()
        hb = st.get("heartbeat", 0)
        out = [
            f"<b>Bot:</b> {'RUNNING' if self._sup.running() else 'STOPPED'}"
            f"{' (paused)' if self._c.pause.is_paused() else ''}"
        ]
        if self._sup.running() and self._sup.started_at:
            out.append(
                f"Uptime {_secs(time.time() - self._sup.started_at)} | auto-restarts {self._sup.restarts}"
            )
        if hb:
            out.append(f"Heartbeat {int(time.time() - hb)}s ago")
        for k in ("connection", "sync", "manage", "scan", "execute"):
            g = st.get("stages", {}).get(k)
            if g:
                out.append(
                    f"{k}: {g['status']} - {html.escape(str(g['detail']))} ({g['at']})"
                )
        out.append(f"Open positions: {len(self._c.analytics.open_positions())}")
        return "\n".join(out)

    def _positions(self, _parts) -> str:
        pos = self._c.analytics.open_positions()
        if not pos:
            return "No open positions."
        return (
            "<pre>"
            + "\n".join(
                f"{p['symbol']} {p['direction']} {p['volume']} @ {p['entry_price']}  P/L {p['profit']}"
                for p in pos
            )
            + "</pre>"
        )

    def _pnl(self, _parts) -> str:
        p = self._c.analytics.recent_overview(limit=1)["pnl"]
        return f"Closed: {p['trades']}\nWin rate: {p['win_rate']}%\nNet: ${p['net']}\nToday: ${p['today']}"

    def _speed(self, _parts) -> str:
        d = self._c.timings.summary()
        if not d["stats"]:
            return "No timing data yet."
        out = [
            f"{k:<15} avg {v['avg']}ms  p95 {v['p95']}ms  max {v['max']}ms"
            for k, v in d["stats"].items()
        ]
        out += [
            f"order {o['symbol']}: {o['ms']}ms, adverse slip {o.get('slippage')}"
            for o in d["orders"][-3:]
        ]
        return "<pre>" + html.escape("\n".join(out)) + "</pre>"

    def _logs(self, parts) -> str:
        n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 25
        return (
            "<pre>"
            + html.escape(
                "\n".join(self._c.bot_log.tail(min(n, 60)))[-3500:] or "(empty)"
            )
            + "</pre>"
        )

    # ---- polling loop (run in a daemon thread)
    def run_forever(self) -> None:
        tg = self._c.telegram
        if not tg.configured:
            log.info("Telegram not configured - command listener disabled")
            return
        offset: Optional[int] = None
        while offset is None:  # skip anything sent while we were offline
            try:
                tg.set_commands([{"command": c, "description": d} for c, d in COMMANDS])
                offset = tg.latest_update_offset()
            except Exception:
                time.sleep(3)
        while True:
            try:
                r = tg.poll(offset)
                if not r.get("ok"):
                    time.sleep(5)
                    continue
                for u in r.get("result", []):
                    offset = u["update_id"] + 1
                    m = u.get("message") or {}
                    text = m.get("text") or ""
                    if str(m.get("chat", {}).get("id")) == str(
                        tg.chat_id
                    ) and text.startswith("/"):
                        tg.send(self.handle(text))
            except Exception:
                time.sleep(3)
