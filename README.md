# VelarBot Monorepo

Enterprise-grade, multi-strategy, multi-market algorithmic trading platform for **MetaTrader 5**, structured as a modern **Next.js frontend** and **Flask REST API / Trading Engine** monorepo.

---

## Architecture Overview

```
velarbot/ (Monorepo root)
├── apps/
│   ├── web/                    # Modern Next.js 14 App Router dashboard (TypeScript + Tailwind)
│   │   ├── src/
│   │   │   ├── app/            # App Router: /, /analytics, /patterns, /login
│   │   │   ├── components/     # Overview, Analytics, and Patterns interactive components
│   │   │   ├── hooks/          # useBotState, adaptive polling, pending action locks
│   │   │   └── lib/            # Types, API client, formatting utilities
│   │   └── public/             # Icons, PWA manifest, service worker
│   │
│   └── api/                    # Flask REST API & Algorithmic Trading Engine
│       ├── velarbot/           # Core algorithmic trading engine, risk, patterns & supervisor
│       ├── control.py          # Supervisor & API server entrypoint
│       ├── main.py             # Standalone bot loop runner
│       ├── tests/              # 22+ unit tests (runs without MT5 required)
│       └── var/                # Local persistence, logs, telemetry & VAPID keys
│
├── package.json                # Monorepo workspace configuration & unified scripts
├── turbo.json                  # Turborepo task pipeline configuration
├── docker-compose.yml          # Container orchestration for development & production
└── .env.example                # Unified environment configuration
```

---

## Quick Start

### 1. Backend / Flask API Setup

```bash
# In Windows PowerShell:
python -m venv venv && .\venv\Scripts\activate
pip install -r apps/api/requirements.txt
copy .env.example .env

# Run supervisor + API server + Telegram bot listener:
python apps/api/control.py
```

The Flask API runs at `http://127.0.0.1:8050`.

### 2. Frontend / Next.js Web App Setup

```bash
# In a separate terminal:
cd apps/web
npm install
npm run dev
```

The Next.js dashboard runs at `http://localhost:3000`.

* In development, requests to `/api/*`, `/login`, and `/logout` are automatically proxied to `http://127.0.0.1:8050` via Next.js rewrites with full cookie and session support.

---

## Monorepo NPM Scripts

From the repository root, you can run:

| Command | Action |
|---|---|
| `npm run dev:web` | Starts the Next.js development server at `http://localhost:3000` |
| `npm run dev:api` | Starts the Flask API & bot supervisor at `http://127.0.0.1:8050` |
| `npm run build` | Builds the Next.js production bundle |
| `npm run start` | Runs the Next.js production server |
| `npm run test:api` | Runs the complete Python unit test suite |
| `npm run lint:web` | Runs Next.js ESLint checks |

---

## Core Applications

### 1. `apps/web` (Next.js 14 App Router)
- **Overview Dashboard (`/`)**:
  - Real-time pipeline stage monitor (`connection`, `sync`, `manage`, `scan`, `execute`, `logs`)
  - Live KPIs: Balance, Equity, Open Positions, Floating P/L, Closed Trades, Win Rate, Net Profit, Today's P/L, Uptime
  - Strategy & Fundamental Control (live switches, regime score, risk-on %, fundamental weight and regime sliders)
  - Active Open Positions with instant one-click market close
  - Closed Trade History with instant link to full analytics
  - Step statistics and order execution latency & slippage analysis
  - Live terminal logs with filter search, syntax coloring, and log clear
- **Analytics Dashboard (`/analytics`)**:
  - Filter bar with quick presets (`today`, `yesterday`, `7d`, `30d`, `90d`, `mtd`, `ytd`, `1y`, `all`), date range, and multi-select chips
  - Performance, Risk, and Activity & Costs KPI groups (28+ statistical metrics)
  - Interactive Chart.js Balance curve & Drawdown % dual-axis line chart
  - Daily P/L bar chart
  - Breakdown table and horizontal bar chart across Symbol, Strategy, Direction, Exit reason, Source, Weekday, Hour, Month
  - Sortable and paginated closed trades table
- **Pattern Research Dashboard (`/patterns`)**:
  - MT5 symbol selector, timeframe selection (`M1` to `D1`), and pattern selector
  - Backtest engine and live scanner
  - Interactive TradingView Lightweight Charts canvas:
    - Candlestick series
    - Drawing tools: Crosshair, Trend lines, Horizontal lines, Fibonacci retracement (with filled colored bands), Measure tool
    - Red pattern overlay lines and neckline / breakout markers
    - Pan left infinite scroll to stream older candles from MT5
- **Authentication (`/login`)**:
  - Session-based authentication with rate-limiting and dark UI.

### 2. `apps/api` (Flask API & Algorithmic Trading Engine)
- **Engine Packages**:
  - `velarbot/broker`: MetaTrader 5 client, order executor, market data feeds, connection guards
  - `velarbot/risk`: Equity-based risk manager, daily loss limits, cooldown periods, correlation filters
  - `velarbot/strategies`: Multi-strategy registry (TrendFollowing, Breakout, Smart Money Concepts)
  - `velarbot/patterns`: Pattern detection and backtesting engine
  - `velarbot/analytics`: Full lifecycle deal reconstruction and metrics calculation
  - `velarbot/runtime`: Supervisor, process watcher, Telegram command listener
  - `velarbot/web`: Flask routes (`dashboard_api`, `analytics_api`, `patterns_api`, `public_api`, `push_api`)

---

## API Endpoints

### Dashboard API (Session Authenticated)
- `GET /api/state`: Full dashboard status and metrics (`?lite=1` for lighter polling)
- `GET /api/logs`: Real-time terminal log stream (`?n=100&q=search`)
- `POST /api/clear-logs`: Truncate log buffer
- `POST /api/close/<ticket>`: Close an open position at market
- `POST /api/{start|stop|restart|pause|resume}`: Supervisor process controls
- `GET/POST /api/strategies`: Strategy enablement and fundamental parameters
- `GET /api/analytics/report`: Filterable metrics report and breakdowns
- `GET /api/analytics/trades`: Filterable paginated trade lifecycle table
- `GET /api/patterns/symbols`: List symbols from connected MT5 terminal
- `GET /api/patterns/data`: Live candle data and detections
- `GET /api/patterns/backtest`: Historical backtest of pattern detections

### Public & External API (`/api/v1`)
Requires `X-API-Key: <key>` header:
- `GET /api/v1/health`
- `GET /api/v1/signals`
- `GET /api/v1/positions`
- `GET /api/v1/performance`
- `GET /api/v1/metrics`
- `GET /api/v1/trades`
- `GET /api/v1/status`
- `POST /api/v1/close/<ticket>`
- `POST /api/v1/pause`
- `POST /api/v1/resume`

---

## Running Tests

All unit tests run independently of MetaTrader 5 using in-memory mock engines:

```bash
# Run tests inside apps/api:
cd apps/api
python -m unittest discover -s tests -t .

# Or run from root via npm:
npm run test:api
```

---

## License

MIT
