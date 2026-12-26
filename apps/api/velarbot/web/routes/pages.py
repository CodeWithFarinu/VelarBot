"""HTML pages (server-rendered shells or static Next.js PWA export)."""

from pathlib import Path

from flask import Blueprint, render_template, send_from_directory

bp = Blueprint("pages", __name__)

SPA_DIR = Path(__file__).resolve().parents[4] / "web" / "out"


def _serve_spa_or_template(page_name: str, template_name: str):
    if SPA_DIR.is_dir():
        target = SPA_DIR / f"{page_name}.html"
        if target.exists():
            return send_from_directory(SPA_DIR, f"{page_name}.html")
        if (SPA_DIR / "index.html").exists():
            return send_from_directory(SPA_DIR, "index.html")
    return render_template(template_name, page=page_name)


@bp.get("/")
def overview():
    return _serve_spa_or_template("index", "overview.html")


@bp.get("/analytics")
def analytics():
    return _serve_spa_or_template("analytics", "analytics.html")


@bp.get("/patterns")
def patterns():
    return _serve_spa_or_template("patterns", "patterns.html")


@bp.get("/backtest")
def backtest_page():
    return _serve_spa_or_template("backtest", "overview.html")


@bp.get("/intelligence")
def intelligence_page():
    return _serve_spa_or_template("intelligence", "overview.html")


@bp.get("/login")
def login_page():
    return _serve_spa_or_template("login", "login.html")
