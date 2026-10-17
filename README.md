# VelarBot

Multi-strategy, multi-market algorithmic trading engine for **MetaTrader 5**, with a Telegram
remote, an installable web dashboard (PWA + push alerts) and a filterable analytics API.

## Run

```bash
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install -r requirements.txt
copy .env.example .env                               # then edit it
python control.py                                    # supervisor + dashboard + Telegram (starts the bot)
```

* Dashboard: <http://127.0.0.1:8050> - **Overview** (live) and **Analytics** (history metrics)
* `python main.py` runs the bot process alone (normally `control.py` launches it for you)
* `python -m unittest discover -s tests -t .` runs the test-suite (no MetaTrader needed)

## Architecture

```
control.py ─► ControlCenter ─► Supervisor ──spawns──► main.py ─► TradingBot
                    │                                              │
                    ├─ Flask app (velarbot/web)                    └─ Scanner → RiskManager → OrderExecutor
                    └─ Telegram command listener                      TradeManager, TradeMonitor
                                 ▲
        ServiceContainer: every service is built ONCE per process and injected
```

| Package | Responsibility |
|---|---|
| `velarbot/config` | typed immutable `Settings`, `Paths`, `SymbolCatalog`, strategy-config store |
| `velarbot/domain` | plain data objects (`Signal`, `OpenPosition`, `CloseEvent`, `Direction`) |
| `velarbot/broker` | the only code that touches MT5: `MT5Client`, `OrderExecutor`, `MarketDataFeed`, `MT5HistoryProvider`, `ConnectionGuard` |
| `velarbot/strategies` | `BaseStrategy` + `TrendFollowing`, `Breakout`, `SMC`; auto-discovered by `StrategyRegistry` |
| `velarbot/filters` | `NewsBlackoutFilter`, `FundamentalBiasModel` |
| `velarbot/risk` | `RiskManager` (sizing + gatekeeping) |
| `velarbot/engine` | `TradingBot` loop, `Scanner`, `TradeManager`, `TradeMonitor` |
| `velarbot/analytics` | `Trade` model, `TradeFilter`, `MetricsCalculator`, `AnalyticsService` |
| `velarbot/notifications` | `TelegramClient`, `PushService`, `NotificationHub`, `ReportBuilder` |
| `velarbot/runtime` | status store, timings, pause flag, log buffer, equity tracker, supervisor, Telegram commands |
| `velarbot/web` | Flask app factory, blueprints, Jinja templates, static JS/CSS (no HTML inside Python) |

Add a strategy: drop a `BaseStrategy` subclass with a `name` into `velarbot/strategies/` - it is
discovered, instantiated once, and shows up on the dashboard.

## Trade history & metrics (no CSV)

History comes **from the connected MetaTrader account** (`history_deals_get`). Deals are grouped by
position into full-lifecycle trades (partial closes included). Whoever connects an account gets
that account's metrics: set `MT5_LOGIN/PASSWORD/SERVER` in `.env`, or leave empty to use the
terminal that is already logged in.

* Strategy attribution: bot trades carry the strategy name in the entry-deal comment; anything with
  a different magic number is `manual`.
* R-multiples use the stop-loss of the *original* order.
* Times are **broker server time** (what the MT5 terminal shows). Set `BROKER_UTC_OFFSET_HOURS`
  if your broker is not on UTC (only affects what "today" means).
* Positions that are partially closed but still open are not counted until fully closed.

### Filters (dashboard, `/api/analytics/*` and `/api/v1/*`)

| Param | Values |
|---|---|
| `preset` | `today yesterday 7d 30d 90d mtd ytd 1y all` (default `90d`) |
| `from`, `to` | `YYYY-MM-DD` (overrides preset) |
| `symbol`, `strategy` | comma separated |
| `direction` | `LONG`, `SHORT` |
| `outcome` | `win`, `loss`, `breakeven` |
| `source` | `bot`, `manual` |
| `exit_reason` | `SL TP Manual Bot Dashboard Stop-out` |
| trades only | `sort`, `order=asc\|desc`, `page`, `page_size` |

```
GET /api/analytics/report?preset=30d&symbol=XAUUSD,EURUSD&strategy=SMC&outcome=loss
GET /api/analytics/trades?from=2026-10-01&to=2026-10-15&sort=net&order=asc&page=1
GET /api/v1/metrics?preset=ytd            (header X-API-Key)
```

`report` returns `summary` (trades, win rate, net/gross, profit factor, expectancy, payoff, avg
win/loss, streaks, durations, costs, max drawdown abs/% , recovery factor, Sharpe, Sortino,
R-multiples, best/worst day...), `breakdowns` (symbol, strategy, direction, exit_reason, source,
weekday, hour, month), `equity` (balance + drawdown curve), `daily`, `options` and `account`.

## Dashboard API (session login)

`GET /api/state`, `GET /api/logs`, `POST /api/clear-logs`, `POST /api/close/<ticket>`,
`POST /api/{start|stop|restart|pause|resume}`, `GET|POST /api/strategies`, `/api/push/*`.
`POST`s need the header `X-Requested-With: dash`.

## `/api/v1` (API key)

`GET health` (public), `signals`, `positions`, `performance`, `metrics`, `trades`, `status`;
`POST close/<ticket>`, `pause`, `resume`. Header `X-API-Key`, keys from `API_KEYS`.
