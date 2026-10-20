"""HTML pages (server-rendered shells; data is fetched by the JS modules)."""

from flask import Blueprint, render_template

bp = Blueprint("pages", __name__)


@bp.get("/")
def overview():
    return render_template("overview.html", page="overview")


@bp.get("/analytics")
def analytics():
    return render_template("analytics.html", page="analytics")

@bp.get("/patterns")
def patterns():
    return render_template("patterns.html", page="patterns")