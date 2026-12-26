"""Web Push (VAPID). Keys are generated once; subscriptions are shared between processes via a JSON file."""

from __future__ import annotations

import base64
import json
import logging
import os
import threading
from typing import List

from velarbot.config.paths import Paths

log = logging.getLogger(__name__)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


class PushService:
    def __init__(self, paths: Paths, vapid_subject: str, default_tag: str = "velarbot"):
        self._paths = paths
        self._subject = vapid_subject
        self._tag = default_tag
        self._lock = threading.Lock()

    # ---- keys
    def public_key(self) -> str:
        """Create VAPID keys if missing; return the public key (base64url)."""
        if self._paths.vapid_private.exists() and self._paths.vapid_public.exists():
            return self._paths.vapid_public.read_text(encoding="utf-8").strip()
        from cryptography.hazmat.primitives import serialization
        from py_vapid import Vapid

        v = Vapid()
        v.generate_keys()
        v.save_key(str(self._paths.vapid_private))
        raw = v.public_key.public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
        pub = _b64(raw)
        self._paths.vapid_public.write_text(pub, encoding="utf-8")
        return pub

    # ---- subscriptions
    def _load(self) -> List[dict]:
        try:
            data = json.loads(
                self._paths.push_subscriptions.read_text(encoding="utf-8")
            )
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save(self, subs: List[dict]) -> None:
        f = self._paths.push_subscriptions
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(subs), encoding="utf-8")
        os.replace(tmp, f)

    def count(self) -> int:
        return len(self._load())

    def add_subscription(self, sub: dict) -> None:
        with self._lock:
            subs = [s for s in self._load() if s.get("endpoint") != sub.get("endpoint")]
            subs.append(sub)
            self._save(subs)

    def remove_subscription(self, endpoint: str) -> None:
        with self._lock:
            self._save([s for s in self._load() if s.get("endpoint") != endpoint])

    # ---- sending
    def send(
        self, title: str, body: str = "", url: str = "/", tag: str | None = None
    ) -> int:
        """Notify every stored subscription. Returns how many succeeded."""
        subs = self._load()
        if not subs:
            return 0
        try:
            from pywebpush import WebPushException, webpush

            self.public_key()
        except ImportError:
            log.warning("Push skipped: pip install pywebpush")
            return 0

        payload = json.dumps(
            {"title": title, "body": body, "url": url, "tag": tag or self._tag}
        )
        sent, dead = 0, []
        for sub in subs:
            try:
                webpush(
                    subscription_info=sub,
                    data=payload,
                    vapid_private_key=str(self._paths.vapid_private),
                    vapid_claims={"sub": self._subject},
                    ttl=3600,
                    timeout=10,
                )
                sent += 1
            except WebPushException as exc:
                code = getattr(getattr(exc, "response", None), "status_code", None)
                if code in (404, 410):
                    dead.append(sub.get("endpoint"))
                else:
                    log.warning("Push error: %s", exc)
            except Exception as exc:
                log.warning("Push error: %s", exc)
        for endpoint in dead:
            self.remove_subscription(endpoint)
        return sent

    def send_async(
        self, title: str, body: str = "", url: str = "/", tag: str | None = None
    ) -> None:
        """Fire-and-forget so callers never block on the network."""
        threading.Thread(
            target=self.send, args=(title, body, url, tag), daemon=True
        ).start()
