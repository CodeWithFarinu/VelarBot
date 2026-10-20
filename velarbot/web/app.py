"""Flask application factory. All HTML/CSS/JS lives in ``templates/`` and ``static/``."""

from __future__ import annotations

import json
import time
from datetime import timedelta
from pathlib import Path

from flask import Flask, Response, send_from_directory

from velarbot.container import ServiceContainer
from velarbot.runtime.supervisor import Supervisor
from velarbot.web.icons import IconFactory
from velarbot.web.routes import analytics_api, dashboard_api, pages, patterns_api, public_api, push_api
from velarbot.web.security import DashboardAuth

WEB_DIR = Path(__file__).resolve().parent


def create_app(container: ServiceContainer, supervisor: Supervisor) -> Flask:
    cfg = container.settings
    app = Flask(__name__, static_folder=None, template_folder=str(WEB_DIR / "templates"))

    auth = DashboardAuth(cfg.web.password)
    app.secret_key = auth.secret_key()
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict",
                      PERMANENT_SESSION_LIFETIME=timedelta(days=30))
    app.json.sort_keys = False
    app.extensions["velarbot"] = container
    app.extensions["supervisor"] = supervisor
    app.extensions["auth"] = auth

    static_dir = WEB_DIR / "static"
    IconFactory().ensure(static_dir / "icons")

    @app.context_processor
    def inject_globals():
        return {"app_name": cfg.app_name, "app_version": cfg.app_version, "auth_enabled": auth.enabled}

    @app.route("/static/<path:filename>")
    def static_files(filename):
        return send_from_directory(static_dir, filename)

    @app.route("/sw.js")
    def service_worker():
        r = send_from_directory(static_dir / "pwa", "sw.js", mimetype="application/javascript")
        r.headers["Cache-Control"] = "no-cache"
        r.headers["Service-Worker-Allowed"] = "/"
        return r

    @app.route("/manifest.json")
    def manifest():
        data = {
            "name": cfg.app_name, "short_name": cfg.app_name,
            "description": f"{cfg.app_name} - algorithmic trading control panel",
            "id": "/", "start_url": "/", "scope": "/", "display": "standalone", "orientation": "any",
            "background_color": "#0b0e14", "theme_color": "#3b82f6",
            "icons": [
                {"src": "/static/icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
                {"src": "/static/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                {"src": "/static/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
            ],
        }
        r = Response(json.dumps(data), mimetype="application/manifest+json")
        r.headers["Cache-Control"] = "no-cache"
        return r

    auth.install(app)
    _reconnect_mt5_lazily(app, container)
    for module in (pages, dashboard_api, analytics_api, patterns_api, push_api, public_api):
        app.register_blueprint(module.bp)
    return app


def _reconnect_mt5_lazily(app: Flask, container: ServiceContainer) -> None:
    """The dashboard may start before the MT5 terminal does - retry the link (throttled) on API calls."""
    last = {"t": 0.0}

    @app.before_request
    def _ensure_mt5():
        from flask import request
        if not request.path.startswith("/api/"):
            return
        if not container.mt5.ipc_alive() and time.time() - last["t"] > 5:
            last["t"] = time.time()
            container.mt5.connect()
