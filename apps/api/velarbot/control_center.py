"""Control center - run THIS instead of main.py:  ``python control.py``

* supervises the bot (start/stop/restart, auto-restart on crash, restart if it hangs)
* listens for Telegram commands (only from TELEGRAM_CHAT_ID)
* serves the web dashboard (installable PWA with push alerts) and the /api/v1 API
"""

from __future__ import annotations

import logging
import sys
import threading

from velarbot.container import ServiceContainer
from velarbot.runtime.logging_setup import configure_logging
from velarbot.runtime.supervisor import Supervisor
from velarbot.runtime.telegram_commands import TelegramCommandListener
from velarbot.web.app import create_app

log = logging.getLogger(__name__)


class ControlCenter:
    def __init__(self, container: ServiceContainer, autostart: bool = True):
        self.c = container
        self.autostart = autostart

    def run(self) -> None:
        cfg = self.c.settings
        web = cfg.web
        if web.host != "127.0.0.1" and not web.password:
            sys.exit(
                "Set DASH_PASSWORD in .env before exposing the dashboard (DASH_HOST is not 127.0.0.1)."
            )

        self.c.mt5.connect()  # best effort - web routes reconnect lazily if the terminal is not up yet

        supervisor = Supervisor(
            cfg, self.c.state, self.c.bot_log, self.c.pause, self.c.notifier
        )
        listener = TelegramCommandListener(self.c, supervisor)
        threading.Thread(target=listener.run_forever, daemon=True).start()
        if self.autostart:
            supervisor.start()

        app = create_app(self.c, supervisor)
        print(f"{cfg.app_name} v{cfg.app_version}")
        print(f"Dashboard: http://{web.host}:{web.port}   (Telegram commands active)")
        print(
            f"API v1:    http://{web.host}:{web.port}/api/v1/  (header X-API-Key required)"
        )
        try:
            app.run(host=web.host, port=web.port, threaded=True)
        finally:
            supervisor.stop()


def run(argv=None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    configure_logging()
    ControlCenter(ServiceContainer(), autostart="--no-autostart" not in argv).run()
