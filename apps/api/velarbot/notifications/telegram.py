"""Thin Telegram Bot API client."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import requests

from velarbot.config.settings import TelegramSettings

log = logging.getLogger(__name__)


class TelegramClient:
    def __init__(self, settings: TelegramSettings):
        self._cfg = settings
        self._base = f"https://api.telegram.org/bot{settings.token}"

    @property
    def configured(self) -> bool:
        return self._cfg.configured

    @property
    def chat_id(self) -> str:
        return self._cfg.chat_id

    def send(self, message: str) -> bool:
        if not self.configured:
            return False
        try:
            r = requests.post(
                f"{self._base}/sendMessage",
                timeout=15,
                json={
                    "chat_id": self._cfg.chat_id,
                    "text": message,
                    "parse_mode": "HTML",
                },
            )
            return r.status_code == 200
        except Exception as exc:
            log.warning("Telegram error: %s", exc)
            return False

    # ---- used by the command listener
    def set_commands(self, commands: List[Dict[str, str]]) -> None:
        requests.post(
            f"{self._base}/setMyCommands", json={"commands": commands}, timeout=15
        )

    def latest_update_offset(self) -> int:
        res = (
            requests.get(f"{self._base}/getUpdates", params={"offset": -1}, timeout=15)
            .json()
            .get("result", [])
        )
        return res[-1]["update_id"] + 1 if res else 0

    def poll(self, offset: Optional[int], timeout: int = 25) -> Dict[str, Any]:
        return requests.get(
            f"{self._base}/getUpdates",
            params={"timeout": timeout, "offset": offset},
            timeout=timeout + 10,
        ).json()
