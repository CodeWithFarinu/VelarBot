"""NGX Stock Portfolio Manager with JSON persistence, P&L attribution and rebalancing analytics."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from velarbot.stocks.catalog import NGX_STOCKS_DATA, US_STOCKS_DATA
from velarbot.stocks.models import PortfolioPosition, PortfolioSummary

log = logging.getLogger(__name__)


class NGXPortfolioManager:
    """Institutional Portfolio Management for Nigerian Exchange (NGX) equities."""

    def __init__(self, data_file: Optional[Path] = None):
        if data_file is None:
            # Default to var/ngx_portfolio.json in the repository
            base_dir = Path(__file__).resolve().parents[3]
            self.data_file = base_dir / "apps" / "api" / "var" / "ngx_portfolio.json"
        else:
            self.data_file = data_file

        self.data_file.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_initialized()

    def _ensure_initialized(self) -> None:
        if not self.data_file.exists():
            initial_data = {
                "currency": "NGN",
                "cash_balance": 1500000.0,  # ₦1.5M liquid cash reserve
                "positions": [
                    {
                        "id": "pos_gtco_1",
                        "symbol": "GTCO",
                        "name": "Guaranty Trust Holding Co Plc",
                        "shares": 25000,
                        "avg_buy_price": 46.50,
                        "target_weight_pct": 25.0,
                    },
                    {
                        "id": "pos_mtnn_1",
                        "symbol": "MTNN",
                        "name": "MTN Nigeria Communications Plc",
                        "shares": 6000,
                        "avg_buy_price": 235.00,
                        "target_weight_pct": 25.0,
                    },
                    {
                        "id": "pos_zenith_1",
                        "symbol": "ZENITHBANK",
                        "name": "Zenith Bank Plc",
                        "shares": 20000,
                        "avg_buy_price": 38.20,
                        "target_weight_pct": 20.0,
                    },
                    {
                        "id": "pos_seplat_1",
                        "symbol": "SEPLAT",
                        "name": "Seplat Energy Plc",
                        "shares": 300,
                        "avg_buy_price": 5200.00,
                        "target_weight_pct": 20.0,
                    },
                ],
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }
            try:
                with open(self.data_file, "w", encoding="utf-8") as f:
                    json.dump(initial_data, f, indent=2)
            except Exception as e:
                log.error("Failed to initialize NGX portfolio file: %s", e)

    def _read_data(self) -> Dict[str, Any]:
        try:
            with open(self.data_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            log.error("Failed to read NGX portfolio file: %s", e)
            return {"currency": "NGN", "cash_balance": 1000000.0, "positions": []}

    def _save_data(self, data: Dict[str, Any]) -> bool:
        try:
            data["last_updated"] = datetime.now(timezone.utc).isoformat()
            with open(self.data_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            return True
        except Exception as e:
            log.error("Failed to write NGX portfolio file: %s", e)
            return False

    def get_portfolio_summary(
        self, live_prices: Optional[Dict[str, float]] = None
    ) -> PortfolioSummary:
        """Computes complete holdings valuation, P&L, weight attribution and rebalancing advice."""
        data = self._read_data()
        cash = float(data.get("cash_balance", 0.0))
        raw_positions = data.get("positions", [])

        total_cost = 0.0
        total_value = 0.0
        computed_positions: List[Dict[str, Any]] = []

        # First pass: calculate total portfolio equity
        for p in raw_positions:
            sym = p["symbol"].upper()
            shares = int(p["shares"])
            buy_px = float(p["avg_buy_price"])
            cost = shares * buy_px
            total_cost += cost

            # Determine current price
            meta = NGX_STOCKS_DATA.get(sym) or US_STOCKS_DATA.get(sym, {})
            cur_px = (live_prices and live_prices.get(sym)) or meta.get(
                "base_price", buy_px
            )
            val = shares * cur_px
            total_value += val

        total_equity = total_value + cash
        total_pnl = total_value - total_cost
        total_pnl_pct = (total_pnl / total_cost * 100.0) if total_cost > 0 else 0.0

        top_gainer: Optional[str] = None
        top_gainer_pct = -99999.0
        top_loser: Optional[str] = None
        top_loser_pct = 99999.0

        # Second pass: calculate weights and individual metrics
        for p in raw_positions:
            sym = p["symbol"].upper()
            meta = NGX_STOCKS_DATA.get(sym) or US_STOCKS_DATA.get(sym, {})
            name = p.get("name") or meta.get("name", sym)
            curr = meta.get("currency", "NGN")
            shares = int(p["shares"])
            buy_px = float(p["avg_buy_price"])
            target_w = float(p.get("target_weight_pct", 0.0))
            cur_px = (live_prices and live_prices.get(sym)) or meta.get(
                "base_price", buy_px
            )

            cost = shares * buy_px
            val = shares * cur_px
            pnl = val - cost
            pnl_pct = (pnl / cost * 100.0) if cost > 0 else 0.0
            actual_w = (val / total_equity * 100.0) if total_equity > 0 else 0.0

            if pnl_pct > top_gainer_pct:
                top_gainer_pct = pnl_pct
                top_gainer = f"{sym} (+{pnl_pct:.1f}%)"
            if pnl_pct < top_loser_pct:
                top_loser_pct = pnl_pct
                top_loser = f"{sym} ({pnl_pct:+.1f}%)"

            # Rebalancing & timing recommendation
            weight_diff = actual_w - target_w
            if pnl_pct >= 25.0 and weight_diff > 5.0:
                recom = "TRIM / LOCK PROFIT (Overweight)"
            elif pnl_pct < -10.0 and weight_diff < -5.0:
                recom = "ACCUMULATE (Underweight Value Dip)"
            elif weight_diff > 8.0:
                recom = "TRIM TO TARGET (Portfolio Drift)"
            elif weight_diff < -8.0:
                recom = "ACCUMULATE TO TARGET"
            else:
                recom = "HOLD / MONITOR (Balanced)"

            computed_positions.append(
                {
                    "id": p.get("id", f"pos_{sym.lower()}"),
                    "symbol": sym,
                    "name": name,
                    "sector": meta.get("sector", "Equities"),
                    "shares": shares,
                    "avg_buy_price": round(buy_px, 2),
                    "current_price": round(cur_px, 2),
                    "cost_basis": round(cost, 2),
                    "current_value": round(val, 2),
                    "unrealized_pnl": round(pnl, 2),
                    "unrealized_pnl_pct": round(pnl_pct, 2),
                    "weight_pct": round(actual_w, 1),
                    "target_weight_pct": round(target_w, 1),
                    "dividend_yield": meta.get("dividend_yield", 0.0),
                    "action_recommendation": recom,
                    "currency": curr,
                }
            )

        return PortfolioSummary(
            total_value=round(total_value, 2),
            total_cost=round(total_cost, 2),
            total_unrealized_pnl=round(total_pnl, 2),
            total_unrealized_pnl_pct=round(total_pnl_pct, 2),
            cash_balance=round(cash, 2),
            total_equity=round(total_equity, 2),
            currency="NGN",
            positions_count=len(computed_positions),
            top_gainer=top_gainer,
            top_loser=top_loser,
            last_updated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            positions=computed_positions,
        )

    def add_or_update_position(
        self,
        symbol: str,
        shares: int,
        avg_buy_price: float,
        target_weight_pct: Optional[float] = None,
        name: Optional[str] = None,
    ) -> bool:
        """Adds a new stock or averages down/up an existing position."""
        data = self._read_data()
        clean = symbol.strip().upper()
        meta = NGX_STOCKS_DATA.get(clean) or US_STOCKS_DATA.get(clean, {})
        full_name = name or meta.get("name", clean)

        positions = data.get("positions", [])
        found = False

        for p in positions:
            if p["symbol"].upper() == clean:
                p["shares"] = int(shares)
                p["avg_buy_price"] = float(avg_buy_price)
                if target_weight_pct is not None:
                    p["target_weight_pct"] = float(target_weight_pct)
                found = True
                break

        if not found:
            positions.append(
                {
                    "id": f"pos_{clean.lower()}_{len(positions) + 1}",
                    "symbol": clean,
                    "name": full_name,
                    "shares": int(shares),
                    "avg_buy_price": float(avg_buy_price),
                    "target_weight_pct": float(target_weight_pct or 10.0),
                }
            )

        data["positions"] = positions
        return self._save_data(data)

    def delete_position(self, symbol: str) -> bool:
        """Removes a stock position from the NGX portfolio."""
        data = self._read_data()
        clean = symbol.strip().upper()
        initial_len = len(data.get("positions", []))
        data["positions"] = [
            p for p in data.get("positions", []) if p["symbol"].upper() != clean
        ]
        if len(data["positions"]) < initial_len:
            return self._save_data(data)
        return False

    def update_cash_balance(self, amount: float) -> bool:
        """Updates available cash reserve for the NGX portfolio."""
        data = self._read_data()
        data["cash_balance"] = max(0.0, float(amount))
        return self._save_data(data)
