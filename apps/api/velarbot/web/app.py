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
from velarbot.web.routes import (
    analytics_api,
    backtest_api,
    dashboard_api,
    pages,
    patterns_api,
    public_api,
    push_api,
    stocks_api,
)
from velarbot.web.security import DashboardAuth

WEB_DIR = Path(__file__).resolve().parent


def create_app(container: ServiceContainer, supervisor: Supervisor) -> Flask:
    cfg = container.settings
    app = Flask(
        __name__, static_folder=None, template_folder=str(WEB_DIR / "templates")
    )

    auth = DashboardAuth(cfg.web.password)
    app.secret_key = auth.secret_key()
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    )
    try:
        from flask_cors import CORS

        CORS(
            app,
            supports_credentials=True,
            origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        )
    except Exception:
        pass

    @app.after_request
    def _cors_headers(response):
        from flask import request

        origin = request.headers.get("Origin")
        if origin in (
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8050",
            "http://127.0.0.1:8050",
        ):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = (
                "Content-Type, X-Requested-With, X-API-Key"
            )
            response.headers["Access-Control-Allow-Methods"] = (
                "GET, POST, OPTIONS, DELETE, PUT"
            )
        return response

    app.json.sort_keys = False
    app.extensions["velarbot"] = container
    app.extensions["supervisor"] = supervisor
    app.extensions["auth"] = auth

    static_dir = WEB_DIR / "static"
    IconFactory().ensure(static_dir / "icons")
    spa_dir = WEB_DIR.parents[2] / "web" / "out"

    @app.context_processor
    def inject_globals():
        return {
            "app_name": cfg.app_name,
            "app_version": cfg.app_version,
            "auth_enabled": auth.enabled,
        }

    @app.route("/_next/<path:filename>")
    def next_static_files(filename):
        if spa_dir.is_dir():
            return send_from_directory(spa_dir / "_next", filename)
        return Response("Not found", 404)

    @app.route("/icons/<path:filename>")
    def icon_files(filename):
        if spa_dir.is_dir() and (spa_dir / "icons" / filename).exists():
            return send_from_directory(spa_dir / "icons", filename)
        return send_from_directory(static_dir / "icons", filename)

    @app.route("/static/<path:filename>")
    def static_files(filename):
        return send_from_directory(static_dir, filename)

    @app.route("/sw.js")
    def service_worker():
        if spa_dir.is_dir() and (spa_dir / "sw.js").exists():
            r = send_from_directory(spa_dir, "sw.js", mimetype="application/javascript")
        else:
            r = send_from_directory(
                static_dir / "pwa", "sw.js", mimetype="application/javascript"
            )
        r.headers["Cache-Control"] = "no-cache"
        r.headers["Service-Worker-Allowed"] = "/"
        return r

    @app.route("/manifest.json")
    def manifest():
        if spa_dir.is_dir() and (spa_dir / "manifest.json").exists():
            r = send_from_directory(
                spa_dir, "manifest.json", mimetype="application/manifest+json"
            )
            r.headers["Cache-Control"] = "no-cache"
            return r
        data = {
            "name": cfg.app_name,
            "short_name": cfg.app_name,
            "description": f"{cfg.app_name} - algorithmic trading control panel",
            "id": "/",
            "start_url": "/",
            "scope": "/",
            "display": "standalone",
            "orientation": "any",
            "background_color": "#0b0e14",
            "theme_color": "#3b82f6",
            "icons": [
                {
                    "src": "/static/icons/icon-192.png",
                    "sizes": "192x192",
                    "type": "image/png",
                    "purpose": "any",
                },
                {
                    "src": "/static/icons/icon-512.png",
                    "sizes": "512x512",
                    "type": "image/png",
                    "purpose": "any",
                },
                {
                    "src": "/static/icons/icon-512.png",
                    "sizes": "512x512",
                    "type": "image/png",
                    "purpose": "maskable",
                },
            ],
        }
        r = Response(json.dumps(data), mimetype="application/manifest+json")
        r.headers["Cache-Control"] = "no-cache"
        return r

    auth.install(app)
    _reconnect_mt5_lazily(app, container)
    for module in (
        pages,
        dashboard_api,
        analytics_api,
        backtest_api,
        patterns_api,
        push_api,
        public_api,
        stocks_api,
    ):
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
