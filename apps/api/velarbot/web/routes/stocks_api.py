"""Stocks & NGX Portfolio Intelligence API Blueprint."""

from __future__ import annotations

import logging

from flask import Blueprint, jsonify, request

from velarbot.stocks.analyzer import StockAnalyzer
from velarbot.stocks.catalog import StockSearchEngine, StockSessionManager
from velarbot.stocks.financials import FinancialReportsEngine
from velarbot.stocks.insider import InsiderTradingTracker
from velarbot.stocks.news import StockNewsSentinel
from velarbot.stocks.portfolio import NGXPortfolioManager

log = logging.getLogger(__name__)

bp = Blueprint("stocks_api", __name__, url_prefix="/api/stocks")
_portfolio_mgr: NGXPortfolioManager | None = None


def get_portfolio_manager() -> NGXPortfolioManager:
    global _portfolio_mgr
    if _portfolio_mgr is None:
        _portfolio_mgr = NGXPortfolioManager()
    return _portfolio_mgr


@bp.get("/overview")
def stocks_overview():
    """Live status of US & NGX stock markets, macro indices, top movers and exchange hours."""
    try:
        statuses = StockSessionManager.get_market_statuses()
        quotes = StockAnalyzer.get_all_quotes()

        top_gainers = [q.to_dict() for q in quotes if q.change_pct > 0][:6]
        top_losers = sorted(
            [q.to_dict() for q in quotes if q.change_pct < 0],
            key=lambda x: x["change_pct"],
        )[:6]

        ngx_quotes = [q for q in quotes if q.market == "NGX"]
        us_quotes = [q for q in quotes if q.market == "US"]

        ngx_gainers = [q.to_dict() for q in ngx_quotes if q.change_pct > 0][:4]
        ngx_losers = sorted(
            [q.to_dict() for q in ngx_quotes if q.change_pct < 0],
            key=lambda x: x["change_pct"],
        )[:4]

        us_gainers = [q.to_dict() for q in us_quotes if q.change_pct > 0][:4]
        us_losers = sorted(
            [q.to_dict() for q in us_quotes if q.change_pct < 0],
            key=lambda x: x["change_pct"],
        )[:4]

        return jsonify(
            {
                "market_statuses": statuses,
                "top_gainers": top_gainers,
                "top_losers": top_losers,
                "ngx_gainers": ngx_gainers,
                "ngx_losers": ngx_losers,
                "us_gainers": us_gainers,
                "us_losers": us_losers,
                "total_tracked_equities": len(quotes),
            }
        )
    except Exception as exc:
        log.error("stocks_overview error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.get("/search")
def stocks_search():
    """Autocomplete & fuzzy search across US and NGX stock universe with live prices."""
    try:
        q = request.args.get("q", "").strip()
        market = request.args.get("market", "all")
        limit = int(request.args.get("limit", 12))

        matches = StockSearchEngine.search(query=q, market=market, limit=limit)
        return jsonify(
            {
                "query": q,
                "count": len(matches),
                "results": matches,
            }
        )
    except Exception as exc:
        log.error("stocks_search error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.get("/quotes")
def stocks_quotes():
    """Live stock quotes and valuation metrics across US and NGX equities."""
    try:
        market = request.args.get("market", "all").lower()
        quotes = StockAnalyzer.get_all_quotes(market=market)
        return jsonify(
            {
                "count": len(quotes),
                "quotes": [q.to_dict() for q in quotes],
            }
        )
    except Exception as exc:
        log.error("stocks_quotes error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.get("/analysis/<symbol>")
def stock_analysis(symbol: str):
    """In-depth technical analysis, news sentiment impact, insider flow, and trade timing recommendations."""
    try:
        clean = symbol.strip().upper()
        analysis = StockAnalyzer.analyze_stock(clean)
        insider = InsiderTradingTracker.get_stock_insider_activity(clean)
        news = StockNewsSentinel.get_stock_news(clean)

        res = analysis.to_dict()
        res["insider_details"] = insider
        res["recent_news"] = news
        return jsonify(res)
    except Exception as exc:
        log.error("stock_analysis error for %s: %s", symbol, exc)
        return jsonify(error=str(exc)), 500


@bp.get("/financials/<symbol>")
def stock_financials(symbol: str):
    """Multi-quarter historical financial statements, YoY comparison, AI audit, and Simply Wall St snowflake."""
    try:
        clean = symbol.strip().upper()
        fin = FinancialReportsEngine.get_stock_financials(clean)
        return jsonify(fin)
    except Exception as exc:
        log.error("stock_financials error for %s: %s", symbol, exc)
        return jsonify(error=str(exc)), 500


@bp.get("/bubbles")
def stock_bubbles():
    """StockBubbles.com.ng / Finviz style market bubbles and heatmap dataset."""
    try:
        market = request.args.get("market", "all").lower()
        quotes = StockAnalyzer.get_all_quotes(market=market)
        bubbles = []
        for q in quotes:
            # Parse market cap to numeric billions for bubble radius
            cap_str = q.market_cap.replace("₦", "").replace("$", "").strip()
            multiplier = 1.0
            if "T" in cap_str:
                multiplier = 1000.0
                try:
                    cap_val = float(cap_str.replace("T", "")) * multiplier
                except Exception:
                    cap_val = 500.0
            elif "B" in cap_str:
                try:
                    cap_val = float(cap_str.replace("B", ""))
                except Exception:
                    cap_val = 100.0
            elif "M" in cap_str:
                try:
                    cap_val = float(cap_str.replace("M", "")) / 1000.0
                except Exception:
                    cap_val = 10.0
            else:
                cap_val = 50.0

            bubbles.append(
                {
                    "symbol": q.symbol,
                    "name": q.name,
                    "market": q.market,
                    "currency": q.currency,
                    "sector": q.sector,
                    "price": q.price,
                    "change": q.change,
                    "change_pct": q.change_pct,
                    "market_cap": q.market_cap,
                    "market_cap_score": cap_val,
                    "pe_ratio": q.pe_ratio,
                    "dividend_yield": q.dividend_yield,
                    "volume": q.volume,
                }
            )
        return jsonify(
            {
                "count": len(bubbles),
                "bubbles": bubbles,
            }
        )
    except Exception as exc:
        log.error("stock_bubbles error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.get("/news")
def stocks_news():
    """Financial headlines, corporate catalysts, and regulatory updates with sentiment ratings."""
    try:
        market = request.args.get("market", "all")
        limit = int(request.args.get("limit", 15))
        news = StockNewsSentinel.get_market_news(market=market, limit=limit)
        return jsonify(
            {
                "count": len(news),
                "news": news,
            }
        )
    except Exception as exc:
        log.error("stocks_news error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.get("/news/<symbol>")
def stock_specific_news(symbol: str):
    """Headlines and sentiment analysis for an individual equity."""
    try:
        clean = symbol.strip().upper()
        news = StockNewsSentinel.get_stock_news(clean)
        sentiment = StockNewsSentinel.compute_sentiment_for_prediction(clean)
        return jsonify(
            {
                "symbol": clean,
                "news": news,
                "sentiment": sentiment,
            }
        )
    except Exception as exc:
        log.error("stock_specific_news error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.get("/insiders")
def stock_insiders():
    """Real-time insider transactions (SEC Form 4 & NGX Director Dealings)."""
    try:
        market = request.args.get("market", "all")
        limit = int(request.args.get("limit", 20))
        txs = InsiderTradingTracker.get_all_transactions(market=market, limit=limit)
        return jsonify(
            {
                "count": len(txs),
                "transactions": txs,
            }
        )
    except Exception as exc:
        log.error("stock_insiders error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.get("/insiders/<symbol>")
def stock_specific_insiders(symbol: str):
    """Insider buying and selling history for a specific stock."""
    try:
        clean = symbol.strip().upper()
        data = InsiderTradingTracker.get_stock_insider_activity(clean)
        return jsonify(data)
    except Exception as exc:
        log.error("stock_specific_insiders error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.get("/portfolio")
def get_portfolio():
    """Returns the stock portfolio summary, holdings, P&L attribution and rebalancing advice."""
    try:
        mgr = get_portfolio_manager()
        # Create a dict of live prices from quotes
        quotes = StockAnalyzer.get_all_quotes(market="all")
        price_map = {q.symbol: q.price for q in quotes}

        summary = mgr.get_portfolio_summary(live_prices=price_map)
        return jsonify(summary.to_dict())
    except Exception as exc:
        log.error("get_portfolio error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.post("/portfolio/add")
def add_portfolio_position():
    """Adds a new stock or updates an existing position in the portfolio."""
    try:
        payload = request.get_json(silent=True) or {}
        symbol = str(payload.get("symbol", "")).strip().upper()
        shares = int(payload.get("shares", 0))
        buy_price = float(payload.get("avg_buy_price", 0.0))
        target_w = payload.get("target_weight_pct")
        target_weight = float(target_w) if target_w is not None else 10.0
        name = payload.get("name")

        if not symbol or shares <= 0 or buy_price <= 0:
            return jsonify(
                error="Valid symbol, positive shares and positive buy price are required"
            ), 400

        mgr = get_portfolio_manager()
        success = mgr.add_or_update_position(
            symbol=symbol,
            shares=shares,
            avg_buy_price=buy_price,
            target_weight_pct=target_weight,
            name=name,
        )

        if not success:
            return jsonify(error="Failed to persist position"), 500

        return jsonify(ok=True, message=f"Position {symbol} saved successfully")
    except Exception as exc:
        log.error("add_portfolio_position error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.post("/portfolio/delete")
def delete_portfolio_position():
    """Deletes a stock position from the portfolio."""
    try:
        payload = request.get_json(silent=True) or {}
        symbol = str(payload.get("symbol", "")).strip().upper()
        if not symbol:
            return jsonify(error="Symbol is required"), 400

        mgr = get_portfolio_manager()
        success = mgr.delete_position(symbol)
        return jsonify(
            ok=success,
            message=f"Position {symbol} removed" if success else "Symbol not found",
        )
    except Exception as exc:
        log.error("delete_portfolio_position error: %s", exc)
        return jsonify(error=str(exc)), 500


@bp.post("/portfolio/cash")
def update_portfolio_cash():
    """Updates the available cash balance for the portfolio."""
    try:
        payload = request.get_json(silent=True) or {}
        amount = float(payload.get("cash_balance", 0.0))

        mgr = get_portfolio_manager()
        success = mgr.update_cash_balance(amount)
        return jsonify(ok=success, cash_balance=amount)
    except Exception as exc:
        log.error("update_portfolio_cash error: %s", exc)
        return jsonify(error=str(exc)), 500
