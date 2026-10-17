# Migration guide - old layout -> new layout

## How to switch

1. Keep your existing `.env` (all variable names are unchanged). New optional ones are in `.env.example`.
2. Copy these files from `bot_logging/logs/` into the new `var/` folder if you want to keep them:
   `strategy_config.json`, `push_subs.json`, `vapid_private.pem`, `vapid_public.txt`, `known_positions.json`.
3. `pip install -r requirements.txt`, then `python control.py` exactly as before.
4. Open <http://127.0.0.1:8050/analytics>.

## File by file

| Old file | New home | What changed |
|---|---|---|
| `main.py` | `main.py` + `velarbot/engine/bot.py` (`TradingBot`) | entry point is 8 lines; the loop is a class with small methods; services injected |
| `control.py` | `control.py` + `velarbot/control_center.py`, `runtime/supervisor.py`, `runtime/telegram_commands.py` | process supervision, Telegram commands and web start-up separated |
| `dashboard.py` (1,400 lines, HTML/CSS/JS in Python strings) | `velarbot/web/` - `app.py`, `security.py`, `icons.py`, `routes/*`, `templates/*`, `static/css`, `static/js/**`, `static/pwa/sw.js` | frontend fully separated; JS split into ES modules |
| `api/v1.py` | `velarbot/web/routes/public_api.py` | no more per-request `RiskManager` + `MT5Executor` + `mt5.initialize()`; adds `/metrics`, `/trades` |
| `scanner.py` | `velarbot/engine/scanner.py` (`Scanner`) | receives its dependencies; no second `RiskManager`; strategies reused |
| `config/settings.py` | `velarbot/config/settings.py`, `config/symbols.py`, `config/paths.py`, `config/env.py` | typed frozen dataclasses loaded once; symbol map generated from a broker suffix |
| `utils/strategy_config.py` | `velarbot/config/strategy_config.py` | class; file re-read only when it changes |
| `utils/mt5_connection.py`, `utils/connection_guard.py`, `execution/mt5_executor.py` (connect/shutdown) | `velarbot/broker/mt5_client.py`, `connection_guard.py` | one lock-protected MT5 gateway, one `initialize()` |
| `execution/mt5_executor.py` | `velarbot/broker/executor.py` (`OrderExecutor`) | + `modify_sltp`, `close_partial` (were raw MT5 calls inside TradeManager) |
| `utils/data_loader.py` (live part) | `velarbot/broker/market_data.py` (`MarketDataFeed`) | the 3 duplicated "fetch candles / closes / ATR" snippets merged |
| `risk/risk_manager.py` | `velarbot/risk/risk_manager.py` | `starting_balance` -> `balance`; balance refresh throttled |
| `trade_management/manager.py` | `velarbot/engine/trade_manager.py` | same BE / partial / trail logic |
| `bot_logging/trade_monitor.py` | `velarbot/engine/trade_monitor.py` + `broker/deal_reasons.py` | returns `CloseEvent` objects |
| `bot_logging/trade_logger.py`, `performance.py`, CSV parts of `utils/status.py`, `telegram_notifier.py`, `export_history.py` | **replaced by** `velarbot/broker/history.py`, `analytics/*` | no CSV anywhere; everything from MT5 history |
| `bot_logging/telegram_notifier.py`, `utils/push.py` | `velarbot/notifications/*` | `NotificationHub` fans out to Telegram + push; reports are text, not CSV attachments |
| `utils/status.py` | `velarbot/runtime/state_store.py`, `timing.py`, `telemetry.py`, `pause_flag.py`, `bot_log.py`, `equity.py` | one class per concern |
| `strategies/*` | `velarbot/strategies/*` | shared `indicators.py`, `bias.py` (class), `take_profit.py`; `generate_signals` stubs removed; instances created once |
| `filters/news_filter.py`, `filters/fundamental_bias.py` | `velarbot/filters/news.py`, `fundamentals.py` | classes; the 5 FX branches are table driven |
| `check_symbols.py` | `scripts/discover_symbols.py` | kept as a diagnostic |
| `static/icons/*` | `velarbot/web/static/icons/*` | your icons kept |

## Removed (dead or unreachable)

* `backtest/`, `run_all_backtests.py`, `download_data.py`, `download_mt5_data.py`, `data/*.csv`,
  `backtest_results_*.csv`, `full_log.txt`: `backtest/engine.py` imports `MIN_RR`, which does not exist in
  `config/settings.py`, so it could not even start; it also drives `generate_signals`, which no
  strategy implemented (they only implement `generate_signals_mtf`). I can build a proper
  multi-timeframe backtester on the new classes if you want one.
* `test_order.py`, `test_risk.py`, `test_smc.py`, `test_trend.py`, `test_breakout.py`,
  `test_data_loader.py`: ad-hoc scripts, replaced by `tests/` (22 unit/integration tests).
* `static/sw.js`, `static/manifest.json`: never served (the dashboard generated its own).
* `portfolio/` (empty), `utils/__init__` style leftovers, `scanner.regime` unused variable,
  unreachable `if volume < vol_min` branch in the executor.

## Initialisation (before -> after)

| Object | Before | After |
|---|---|---|
| `RiskManager` | `main.py`, `Scanner.__init__`, `dashboard`, every `/api/v1/close` call | once, in `ServiceContainer` |
| `MT5Executor` / `mt5.initialize()` | bot, dashboard, every `/api/v1/close`, several helpers | one `MT5Client` per process |
| strategy objects | rebuilt for every symbol on every scan | built once by `StrategyRegistry` |
| strategy-config JSON | re-read from disk many times per scan | cached, re-read on file change |
| `SYMBOL_MAP` reversal | rebuilt in 6 places | `SymbolCatalog.to_internal` |
| magic number `20260918` | hard-coded in 4 files | `settings.bot_magic` |
| ATR | 5 copies | `strategies/indicators.py` |

## Behaviour changes you should know about

1. **History/metrics come from MT5**; "today" and all timestamps are *broker server time*.
2. **Hourly / daily Telegram reports are text summaries** (no CSV files attached any more).
3. **`/api/v1/*` no longer needs the dashboard session or the `X-Requested-With` header.**
   Before, setting `DASH_PASSWORD` made every `/api/v1` call fail with "login required", because the
   dashboard guard ran first. API keys are now the only auth on `/api/v1`.
4. `/api/v1/status` now reports the real running state (it was hard-coded to `true`).
5. Log lines are now `YYYY-MM-DD HH:MM:SS LEVEL message` (standard `logging`).
6. Telegram is skipped silently (no network call) when no token is configured.

## Found in the old code and deliberately NOT changed (needs your decision)

* **Daily loss limit was never enforced.** `RiskManager.update_daily_pnl()` was never called, so
  `daily_pnl` stayed 0 and the 20 % cap could never trigger. It is now wired to MT5 history behind
  `ENFORCE_DAILY_LOSS_LIMIT` (default `false` = identical to before).
* **Loss cooldown was never enforced.** `register_loss()` was never called. The bot now calls it on every
  losing close, but the cooldown is only applied with `ENFORCE_LOSS_COOLDOWN=true` (default `false`).
* **R-multiple in trade management shrinks after break-even.** `TradeManager` recomputes risk from the
  *current* stop, which after BE is 5 % of the original risk, so "1.5R" is reached almost immediately and
  the partial close fires right after BE. Storing the initial risk per ticket would fix it; this changes
  live behaviour, so I left it as it was.
* **News calendar is a placeholder** (fixed example days each month, see `filters/news.py`).
* **Drawdown peak resets whenever the bot restarts** (in-memory), as before.
* The two icon PNGs are ~1.4 MB each; compress them for faster PWA installs.
