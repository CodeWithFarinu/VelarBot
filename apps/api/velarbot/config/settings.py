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
    risk_per_trade: float = 0.0085
    max_daily_loss: float = 0.05
    max_simultaneous_trades: int = 4
    max_correlated_exposure: int = 1
    loss_cooldown_minutes: int = 8
    min_rr: float = 1.05
    min_stop_spread_multiple: float = 4.0
    fallback_balance: float = 1000.0
    max_drawdown_pct: float = 0.10
    # Enforced risk management rules
    enforce_daily_loss_limit: bool = True
    enforce_loss_cooldown: bool = True
    max_open_risk: float = 0.05
    min_lot_risk_tolerance: float = 1.15
    max_consecutive_losses: int = 3
    consecutive_loss_pause_minutes: int = 30
    market_closed_cooldown_minutes: int = 15
    entry_drift_r: float = 0.25
    max_sl_atr_mult: float = 2.5
    daily_profit_target: float = 0.025
    daily_profit_cap_usd: float = 27.50
    lock_on_daily_target: bool = True


@dataclass(frozen=True)
class MarketSettings:
    min_h1_ema_sep_atr: float = 0.25
    allowed_hours_utc: Tuple[int, ...] = tuple(
        range(7, 17)
    )  # London Core (07:00-11:30) & NY Overlap (13:00-16:30) UTC
    max_spread_mult: float = 2.5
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
    be_trigger_r: float = (
        1.00  # Breakeven move at +1.00R (trade secures 1R before breakeven move)
    )
    be_buffer_fraction: float = 0.05  # Buffer to cover commission & spread
    lock_trigger_r: float = 1.50  # Lock in profit at +1.50R
    lock_r_amount: float = 0.50  # Guarantees +0.50R profit locked in bank!
    tp_expansion_r: float = 3.0  # Max runner target
    partial_close_r: float = 1.50  # Bank partial profit at +1.50R
    partial_pct: float = 0.50  # 50% partial bank
    trail_atr_mult: float = 2.0  # Trailing stop at 2.0 ATR (gives breathing room for volatile assets like Gold)
    trail_after_partial: bool = (
        True  # Trailing begins ONLY after partial profit has been secured!
    )
    min_trail_atr_frac: float = 0.15
    auto_daily_target_close: bool = (
        True  # Automatically bank position once daily target is met!
    )
    scalp_profit_auto_close: bool = (
        True  # Continuous scalp mode: auto-close with high-water ratchet
    )
    scalp_profit_target_usd: float = (
        1.50  # Minimum scalp profit to protect on early stall/reversal
    )
    scalp_pullback_arm_usd: float = (
        1.80  # Dollar peak at which 20% pullback ratchet arms ($3.00 in live .env)
    )
    scalp_neutral_bank_usd: float = (
        2.00  # Neutral-momentum bank target ($2.00 default; $4.20 in live .env)
    )
    scalp_profit_max_usd: float = (
        4.50  # Hard scalp ceiling to bank even if accelerating
    )
    max_loss_per_trade_usd: float = (
        6.00  # Hard loss cap per trade so 1 loss never wipes out 5 wins
    )
    early_loss_cut_r: float = (
        -0.68
    )  # Cut dead losers early only on CRITICAL reversal <= -0.68R


@dataclass(frozen=True)
class AnalyticsSettings:
    default_days: int = 90
    cache_ttl_sec: float = 10.0
    # MT5 stamps deals in broker server time. JustMarkets = 2.0 (EET); Exness = 0.
    broker_utc_offset_hours: float = 2.0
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
class GeminiSettings:
    api_key: str = ""
    model: str = "gemini-2.5-pro"
    enabled: bool = True
    pre_trade_gate: bool = True
    position_monitor: bool = True
    monitor_interval_sec: int = 90
    use_google_search: bool = True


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
    gemini: GeminiSettings = field(default_factory=GeminiSettings)


DEFAULT_STRATEGY_CONFIG = {
    "global_enabled": {
        "TrendFollowing": False,
        "Breakout": False,
        "SMC": False,
        "Swing": True,
    },
    "per_symbol": {
        "USDJPY": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": True,
        },
        "EURUSD": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": True,
        },
        "EURJPY": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": True,
        },
        "USOIL": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": True,
        },
        "XAUUSD": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": True,
        },
        "BTCUSD": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": True,
        },
        "GBPUSD": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": False,
        },
        "GBPJPY": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": False,
        },
        "ETHUSD": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": False,
        },
        "US30": {
            "TrendFollowing": False,
            "Breakout": False,
            "SMC": False,
            "Swing": False,
        },
    },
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
    only_raw = os.getenv("ONLY_SYMBOLS", "").strip()
    if only_raw:
        active_syms = tuple(s.strip().upper() for s in only_raw.split(",") if s.strip())
        catalog = SymbolCatalog(
            symbols=active_syms, suffix=os.getenv("BROKER_SYMBOL_SUFFIX", "m")
        )
    else:
        catalog = SymbolCatalog(suffix=os.getenv("BROKER_SYMBOL_SUFFIX", "m"))

    return Settings(
        app_name=os.getenv("APP_NAME", "VelarBot").strip() or "VelarBot",
        app_version=__version__,
        bot_magic=int(os.getenv("BOT_MAGIC", "20260918")),
        paths=paths,
        catalog=catalog,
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
            risk_per_trade=float(os.getenv("RISK_PER_TRADE", "0.0085")),
            max_daily_loss=float(os.getenv("MAX_DAILY_LOSS", "0.05")),
            max_simultaneous_trades=int(os.getenv("MAX_SIMULTANEOUS_TRADES", "4")),
            max_drawdown_pct=float(os.getenv("MAX_DRAWDOWN_PCT", "0.10")),
            enforce_daily_loss_limit=env_bool("ENFORCE_DAILY_LOSS_LIMIT", True),
            enforce_loss_cooldown=env_bool("ENFORCE_LOSS_COOLDOWN", True),
            max_open_risk=float(os.getenv("MAX_OPEN_RISK", "0.05")),
            entry_drift_r=float(os.getenv("ENTRY_DRIFT_R", "0.25")),
            market_closed_cooldown_minutes=int(
                os.getenv("MARKET_CLOSED_COOLDOWN_MINUTES", "15")
            ),
            daily_profit_target=float(os.getenv("DAILY_PROFIT_TARGET", "0.025")),
            daily_profit_cap_usd=float(os.getenv("DAILY_PROFIT_CAP_USD", "27.50")),
            lock_on_daily_target=env_bool("LOCK_ON_DAILY_TARGET", True),
            min_lot_risk_tolerance=float(os.getenv("MIN_LOT_RISK_TOLERANCE", "1.25")),
        ),
        market=MarketSettings(
            timeframe_entry=os.getenv("TIMEFRAME_ENTRY", "M5").strip().upper() or "M5",
            timeframe_structure=os.getenv("TIMEFRAME_STRUCTURE", "M15").strip().upper()
            or "M15",
            timeframe_bias=os.getenv("TIMEFRAME_BIAS", "H1").strip().upper() or "H1",
        ),
        runtime=RuntimeSettings(
            scan_interval_sec=int(os.getenv("SCAN_INTERVAL_SEC", "5")),
        ),
        trade_management=TradeManagementSettings(
            be_trigger_r=float(os.getenv("BE_TRIGGER_R", "1.00")),
            lock_trigger_r=float(os.getenv("LOCK_TRIGGER_R", "1.35")),
            lock_r_amount=float(os.getenv("LOCK_R_AMOUNT", "0.65")),
            tp_expansion_r=float(os.getenv("TP_EXPANSION_R", "3.0")),
            partial_close_r=float(os.getenv("PARTIAL_CLOSE_R", "1.35")),
            partial_pct=float(os.getenv("PARTIAL_PCT", "0.50")),
            trail_atr_mult=float(os.getenv("TRAIL_ATR_MULT", "1.5")),
            trail_after_partial=env_bool("TRAIL_AFTER_PARTIAL", True),
            auto_daily_target_close=env_bool("AUTO_DAILY_TARGET_CLOSE", True),
            scalp_profit_auto_close=env_bool("SCALP_PROFIT_AUTO_CLOSE", True),
            scalp_profit_target_usd=float(os.getenv("SCALP_PROFIT_TARGET_USD", "2.50")),
            scalp_pullback_arm_usd=float(os.getenv("SCALP_PULLBACK_ARM_USD", "3.00")),
            scalp_neutral_bank_usd=float(os.getenv("SCALP_NEUTRAL_BANK_USD", "4.20")),
            scalp_profit_max_usd=float(os.getenv("SCALP_PROFIT_MAX_USD", "8.00")),
            max_loss_per_trade_usd=float(os.getenv("MAX_LOSS_PER_TRADE_USD", "6.00")),
            early_loss_cut_r=float(os.getenv("EARLY_LOSS_CUT_R", "-0.68")),
        ),
        analytics=AnalyticsSettings(
            broker_utc_offset_hours=float(os.getenv("BROKER_UTC_OFFSET_HOURS", "2.0")),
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
        gemini=GeminiSettings(
            api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-pro").strip()
            or "gemini-2.5-pro",
            enabled=env_bool("GEMINI_ENABLED", True),
            pre_trade_gate=env_bool("GEMINI_PRE_TRADE_GATE", True),
            position_monitor=env_bool("GEMINI_POSITION_MONITOR", True),
            monitor_interval_sec=int(os.getenv("GEMINI_MONITOR_INTERVAL_SEC", "90")),
            use_google_search=env_bool("GEMINI_USE_GOOGLE_SEARCH", True),
        ),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings singleton."""
    return load_settings()
