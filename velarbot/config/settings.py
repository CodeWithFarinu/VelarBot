"""Typed, immutable application settings - loaded exactly once per process.

Everything that used to be a module-level constant in ``config/settings.py`` (or hard-coded
in five other files, e.g. the magic number ``20260918``) is a field here.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, FrozenSet, Optional, Tuple

from velarbot import __version__
from velarbot.config.env import env_bool, load_dotenv
from velarbot.config.paths import Paths
from velarbot.config.symbols import SymbolCatalog

BASE_DIR = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class TelegramSettings:
    token: str = ""
    chat_id: str = ""

    @property
    def configured(self) -> bool:
        return bool(self.token and self.chat_id)


@dataclass(frozen=True)
class Mt5Settings:
    """Optional explicit login. Leave empty to attach to the terminal that is already logged in."""

    login: Optional[int] = None
    password: str = ""
    server: str = ""
    path: str = ""
    order_deviation: int = 30
    partial_close_deviation: int = 20


@dataclass(frozen=True)
class RiskSettings:
    risk_per_trade: float = 0.05
    max_daily_loss: float = 0.20
    max_simultaneous_trades: int = 4
    max_correlated_exposure: int = 1
    loss_cooldown_minutes: int = 15
    min_rr: float = 1.8
    min_stop_spread_multiple: float = 4.0
    fallback_balance: float = 100.0
    max_drawdown_pct: float = 0.15
    # Two documented rules that the original code never actually enforced
    # (update_daily_pnl()/register_loss() were never called). Off = identical to old behaviour.
    enforce_daily_loss_limit: bool = True
    enforce_loss_cooldown: bool = True
    max_open_risk: float = 0.15
    min_lot_risk_tolerance: float = 1.15
    max_consecutive_losses: int = 5
    consecutive_loss_pause_minutes: int = 60
    market_closed_cooldown_minutes: int = 30
    entry_drift_r: float = 0.25
    max_sl_atr_mult: float = 2.5


@dataclass(frozen=True)
class MarketSettings:
    min_h1_ema_sep_atr: float = 0.25
    allowed_hours_utc: Tuple[int, ...] = tuple(sorted(set(range(0, 9)) | set(range(7, 16)) | set(range(12, 21))))  # Tokyo+London+NY UTC
    max_spread_mult: float = 3.0
    news_window_minutes: int = 15
    timeframe_entry: str = "M5"
    timeframe_structure: str = "M15"
    timeframe_bias: str = "H1"


@dataclass(frozen=True)
class RuntimeSettings:
    scan_interval_sec: int = 30
    close_poll_sec: int = 5
    daily_report_hour: int = 23
    hang_seconds: int = 180
    equity_curve_enabled: bool = True
    log_rotate_bytes: int = 5_000_000


@dataclass(frozen=True)
class TradeManagementSettings:
    be_trigger_r: float = 1.0
    be_buffer_fraction: float = 0.05
    partial_close_r: float = 1.5
    partial_pct: float = 0.5
    trail_atr_mult: float = 1.5
    trail_after_partial: bool = True
    min_trail_atr_frac: float = 0.1


@dataclass(frozen=True)
class AnalyticsSettings:
    default_days: int = 90
    cache_ttl_sec: float = 10.0
    # MT5 stamps deals in broker server time. Exness = 0; set this for other brokers.
    broker_utc_offset_hours: float = 0.0
    max_curve_points: int = 1500


@dataclass(frozen=True)
class WebSettings:
    host: str = "127.0.0.1"
    port: int = 8050
    password: str = ""


@dataclass(frozen=True)
class FundamentalSettings:
    api_url: str = ""
    api_key: str = ""
    cache_seconds: int = 60


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_version: str
    bot_magic: int
    paths: Paths
    catalog: SymbolCatalog
    telegram: TelegramSettings
    mt5: Mt5Settings
    risk: RiskSettings
    market: MarketSettings
    runtime: RuntimeSettings
    trade_management: TradeManagementSettings
    analytics: AnalyticsSettings
    web: WebSettings
    fundamentals: FundamentalSettings
    api_keys: FrozenSet[str]
    vapid_subject: str
    strategy_defaults: Dict = field(default_factory=dict)


DEFAULT_STRATEGY_CONFIG = {
    "global_enabled": {"TrendFollowing": True, "Breakout": True, "SMC": True},
    "per_symbol": {},
    "fundamental_weight": 0.35,
    "min_regime_score": 0.15,
}


def _opt_int(name: str) -> Optional[int]:
    raw = os.getenv(name, "").strip()
    return int(raw) if raw.isdigit() else None


def load_settings(base_dir: Path = BASE_DIR) -> Settings:
    """Build Settings from ``.env`` + environment. Prefer :func:`get_settings`."""
    load_dotenv(base_dir / ".env")
    var_dir = Path(os.getenv("VELARBOT_DATA_DIR", str(base_dir / "var")))
    paths = Paths(base_dir=base_dir, var_dir=var_dir).ensure()

    return Settings(
        app_name="VelarBot",
        app_version=__version__,
        bot_magic=20260918,
        paths=paths,
        catalog=SymbolCatalog(suffix=os.getenv("BROKER_SYMBOL_SUFFIX", "m")),
        telegram=TelegramSettings(
            token=os.getenv("TELEGRAM_TOKEN", ""),
            chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
        ),
        mt5=Mt5Settings(
            login=_opt_int("MT5_LOGIN"),
            password=os.getenv("MT5_PASSWORD", ""),
            server=os.getenv("MT5_SERVER", ""),
            path=os.getenv("MT5_PATH", ""),
        ),
        risk=RiskSettings(
            max_drawdown_pct=float(os.getenv("MAX_DRAWDOWN_PCT", "0.15")),
            enforce_daily_loss_limit=env_bool("ENFORCE_DAILY_LOSS_LIMIT", True),
            enforce_loss_cooldown=env_bool("ENFORCE_LOSS_COOLDOWN", True),
            max_open_risk=float(os.getenv("MAX_OPEN_RISK", "0.15")),
            entry_drift_r=float(os.getenv("ENTRY_DRIFT_R", "0.25")),
            market_closed_cooldown_minutes=int(os.getenv("MARKET_CLOSED_COOLDOWN_MINUTES", "30")),
        ),
        market=MarketSettings(),
        runtime=RuntimeSettings(),
        trade_management=TradeManagementSettings(),
        analytics=AnalyticsSettings(
            broker_utc_offset_hours=float(os.getenv("BROKER_UTC_OFFSET_HOURS", "0")),
        ),
        web=WebSettings(
            host=os.getenv("DASH_HOST", "127.0.0.1"),
            port=int(os.getenv("DASH_PORT", "8050")),
            password=os.getenv("DASH_PASSWORD", ""),
        ),
        fundamentals=FundamentalSettings(
            api_url=os.getenv("FUNDAMENTAL_API_URL", ""),
            api_key=os.getenv("FUNDAMENTAL_API_KEY", ""),
        ),
        api_keys=frozenset(filter(None, os.getenv("API_KEYS", "").split(","))),
        vapid_subject=os.getenv("VAPID_SUBJECT", "mailto:admin@example.com"),
        strategy_defaults=DEFAULT_STRATEGY_CONFIG,
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings singleton."""
    return load_settings()
