"""Dashboard authentication, CSRF header check and login rate limiting."""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Dict, List

from flask import (
    Flask,
    Response,
    jsonify,
    render_template,
    request,
    send_from_directory,
    session,
)

# Reachable without a login (the browser fetches PWA assets without cookies).
PUBLIC_PATHS = {"/manifest.json", "/sw.js", "/login"}
PUBLIC_PREFIXES = ("/static/", "/_next/", "/icons/")
# /api/v1 has its own API-key auth and must not need a dashboard session or CSRF header.
API_V1_PREFIX = "/api/v1/"


class DashboardAuth:
    MAX_FAILS, WINDOW_SEC = 5, 300

    def __init__(self, password: str):
        self._password = password
        self._fails: Dict[str, List[float]] = {}

    @property
    def enabled(self) -> bool:
        return bool(self._password)

    def secret_key(self) -> str:
        return hashlib.sha256(("forexbot-dash:" + self._password).encode()).hexdigest()

    # ---- hooks
    def before_request(self):
        if request.method == "OPTIONS":
            return Response(status=200)
        if request.path.startswith(API_V1_PREFIX):
            return None
        if (
            request.method == "POST"
            and request.headers.get("X-Requested-With") != "dash"
        ):
            return Response("Forbidden", 403)
        if request.path in PUBLIC_PATHS or request.path.startswith(PUBLIC_PREFIXES):
            return None
        if self.enabled and not session.get("auth"):
            if request.path.startswith("/api/") or request.method == "POST":
                return jsonify(error="login required"), 401
            return render_template("login.html")
        return None

    # ---- login/logout
    def login(self):
        ip = request.remote_addr or "?"
        now = time.time()
        fails = [t for t in self._fails.get(ip, []) if now - t < self.WINDOW_SEC]
        if len(fails) >= self.MAX_FAILS:
            return jsonify(error="Too many attempts. Try again in a few minutes."), 429
        given = str((request.get_json(silent=True) or {}).get("password", ""))
        if self.enabled and hmac.compare_digest(
            given.encode(), self._password.encode()
        ):
            session.permanent = True
            session["auth"] = True
            self._fails.pop(ip, None)
            return jsonify(ok=True)
        self._fails[ip] = fails + [now]
        time.sleep(0.5)
        return jsonify(error="Incorrect password."), 401

    @staticmethod
    def logout():
        session.clear()
        return jsonify(ok=True)

    def install(self, app: Flask) -> None:
        app.before_request(self.before_request)
        app.post("/login")(self.login)
        app.post("/logout")(self.logout)
