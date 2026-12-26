"""ServiceContainer - the ONE place where objects are built and wired together.

Every service is created lazily, exactly once per process, and shared. This removes the old
pattern where RiskManager / MT5Executor / mt5.initialize() were created again in main.py, in the
Scanner, in the dashboard and on every ``/api/v1/close`` call.
"""

from __future__ import annotations

from functools import cached_property

from velarbot.ai_agents.gemini_monitor import GeminiMonitor
from velarbot.analytics.background_optimizer import BackgroundOptimizer
from velarbot.analytics.metrics import MetricsCalculator
from velarbot.analytics.service import AnalyticsService
from velarbot.analytics.time_machine import TimeMachine
from velarbot.analytics.trade_learning import TradeLearningEngine
from velarbot.broker.connection_guard import ConnectionGuard
from velarbot.broker.executor import OrderExecutor
from velarbot.broker.history import MT5HistoryProvider
from velarbot.broker.history_vault import HistoryVault
from velarbot.broker.market_data import MarketDataFeed
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.settings import Settings, get_settings
from velarbot.config.strategy_config import StrategyConfigStore
from velarbot.engine.bot import TradingBot
from velarbot.engine.scanner import Scanner
from velarbot.engine.trade_manager import TradeManager
from velarbot.engine.trade_monitor import TradeMonitor
from velarbot.filters.fundamentals import FundamentalBiasModel
from velarbot.filters.news import NewsBlackoutFilter
from velarbot.filters.news_sentinel import NewsSentinel
from velarbot.notifications.hub import NotificationHub
from velarbot.notifications.reports import ReportBuilder
from velarbot.notifications.telegram import TelegramClient
from velarbot.notifications.webpush import PushService
from velarbot.patterns.base import PatternContext
from velarbot.patterns.registry import PatternRegistry
from velarbot.patterns.service import PatternService
from velarbot.quant.ml_ensemble import PropMLEnsembleEngine
from velarbot.risk.risk_manager import RiskManager
from velarbot.runtime.bot_log import BotLog
from velarbot.runtime.equity import EquityTracker
from velarbot.runtime.pause_flag import PauseFlag
from velarbot.runtime.state_store import StateStore
from velarbot.runtime.telemetry import Telemetry
from velarbot.runtime.timing import TimingLog
from velarbot.strategies.base import StrategyContext
from velarbot.strategies.registry import StrategyRegistry


class ServiceContainer:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    # ---- infrastructure -------------------------------------------------
    @cached_property
    def mt5(self) -> MT5Client:
        return MT5Client(self.settings.mt5)

    @cached_property
    def state(self) -> StateStore:
        return StateStore(self.settings.paths.state_file)

    @cached_property
    def timings(self) -> TimingLog:
        return TimingLog(self.settings.paths.timing_file)

    @cached_property
    def telemetry(self) -> Telemetry:
        return Telemetry(self.state, self.timings)

    @cached_property
    def pause(self) -> PauseFlag:
        return PauseFlag(self.settings.paths.pause_flag)

    @cached_property
    def bot_log(self) -> BotLog:
        p = self.settings.paths
        return BotLog(
            p.bot_log, p.log_clear_offset, self.settings.runtime.log_rotate_bytes
        )

    @cached_property
    def equity(self) -> EquityTracker:
        return EquityTracker(
            self.settings.paths.equity_file,
            self.mt5.account_snapshot,
            self.settings.risk.max_drawdown_pct,
            self.settings.runtime.equity_curve_enabled,
        )

    @cached_property
    def strategy_config(self) -> StrategyConfigStore:
        return StrategyConfigStore(
            self.settings.paths.strategy_config, self.settings.strategy_defaults
        )

    # ---- notifications --------------------------------------------------
    @cached_property
    def telegram(self) -> TelegramClient:
        return TelegramClient(self.settings.telegram)

    @cached_property
    def push(self) -> PushService:
        return PushService(self.settings.paths, self.settings.vapid_subject)

    @cached_property
    def notifier(self) -> NotificationHub:
        return NotificationHub(self.telegram, self.push, self.settings.app_name)

    # ---- analytics (MT5 history) ---------------------------------------
    @cached_property
    def history_provider(self) -> MT5HistoryProvider:
        return MT5HistoryProvider(
            self.mt5,
            self.settings.catalog,
            self.settings.analytics,
            self.settings.bot_magic,
        )

    @cached_property
    def analytics(self) -> AnalyticsService:
        a = self.settings.analytics
        return AnalyticsService(
            self.history_provider,
            MetricsCalculator(a.max_curve_points),
            a.cache_ttl_sec,
            a.default_days,
        )

    @cached_property
    def reports(self) -> ReportBuilder:
        return ReportBuilder(self.analytics)

    # ---- trading ---------------------------------------------------------
    @cached_property
    def history_vault(self) -> HistoryVault:
        return HistoryVault(self.settings.paths.var_dir / "history_vault")

    @cached_property
    def feed(self) -> MarketDataFeed:
        return MarketDataFeed(self.mt5, self.settings.catalog, vault=self.history_vault)

    @cached_property
    def risk(self) -> RiskManager:
        s = self.settings
        return RiskManager(
            self.mt5,
            s.catalog,
            s.risk,
            s.bot_magic,
            self.analytics.realized_pnl_today,
            state_dir=s.paths.var_dir,
        )

    @cached_property
    def executor(self) -> OrderExecutor:
        s = self.settings
        return OrderExecutor(
            self.mt5, s.catalog, self.risk, self.telemetry, s.mt5, s.bot_magic
        )

    @cached_property
    def guard(self) -> ConnectionGuard:
        return ConnectionGuard(self.mt5, self.telemetry)

    @cached_property
    def strategies(self) -> StrategyRegistry:
        m = self.settings.market
        return StrategyRegistry(
            StrategyContext(
                min_h1_ema_sep_atr=m.min_h1_ema_sep_atr,
                allowed_hours_utc=m.allowed_hours_utc,
                broker_utc_offset_hours=self.settings.analytics.broker_utc_offset_hours,
            )
        )

    @cached_property
    def news(self) -> NewsBlackoutFilter:
        return NewsBlackoutFilter(
            self.settings.catalog, self.settings.market.news_window_minutes
        )

    @cached_property
    def fundamentals(self) -> FundamentalBiasModel:
        return FundamentalBiasModel(self.feed, self.settings.fundamentals)

    @cached_property
    def ml_ensemble(self) -> PropMLEnsembleEngine:
        return PropMLEnsembleEngine(
            model_path=self.settings.paths.var_dir / "ml_prop_models.pkl",
            broker_utc_offset_hours=self.settings.analytics.broker_utc_offset_hours,
        )

    @cached_property
    def scanner(self) -> Scanner:
        s = self.settings
        return Scanner(
            self.mt5,
            self.feed,
            s.catalog,
            self.strategies,
            self.strategy_config,
            self.news,
            self.fundamentals,
            self.risk,
            s.market,
            s.risk,
            learning=self.learning,
            broker_utc_offset_hours=s.analytics.broker_utc_offset_hours,
            ml_ensemble=self.ml_ensemble,
        )

    @cached_property
    def gemini_monitor(self) -> GeminiMonitor:
        return GeminiMonitor(self.settings.gemini)

    @cached_property
    def trade_manager(self) -> TradeManager:
        s = self.settings
        return TradeManager(
            self.mt5,
            s.catalog,
            self.feed,
            self.executor,
            s.trade_management,
            risk=self.risk,
            gemini_monitor=self.gemini_monitor,
            news_sentinel=self.news_sentinel,
        )

    @cached_property
    def monitor(self) -> TradeMonitor:
        return TradeMonitor(
            self.mt5, self.settings.catalog, self.settings.paths.known_positions
        )

    @cached_property
    def learning(self) -> TradeLearningEngine:
        return TradeLearningEngine(
            self.settings.paths.var_dir / "trade_learning_db.json"
        )

    @cached_property
    def time_machine(self) -> TimeMachine:
        return TimeMachine(default_replays=10000)

    @cached_property
    def news_sentinel(self) -> NewsSentinel:
        return NewsSentinel(cache_ttl_sec=180)

    @cached_property
    def background_optimizer(self) -> BackgroundOptimizer:
        return BackgroundOptimizer(
            feed=self.feed,
            catalog=self.settings.catalog,
            strategies=self.strategies,
            learning=self.learning,
            gemini_monitor=self.gemini_monitor,
        )

    @cached_property
    def bot(self) -> TradingBot:
        s = self.settings
        return TradingBot(
            self.mt5,
            self.guard,
            self.risk,
            self.scanner,
            self.executor,
            self.trade_manager,
            self.monitor,
            self.notifier,
            self.reports,
            self.equity,
            self.pause,
            self.telemetry,
            self.timings,
            s.runtime,
            s.app_name,
            s.app_version,
            pattern_service=self.patterns,
            learning=self.learning,
            time_machine=self.time_machine,
            news_sentinel=self.news_sentinel,
            gemini_monitor=self.gemini_monitor,
            background_optimizer=self.background_optimizer,
        )

    @cached_property
    def patterns_registry(self) -> PatternRegistry:
        return PatternRegistry(
            PatternContext(
                pivot_order=3,
                min_separation=5,
                max_span=80,
                max_confirmation_bars=35,
                peak_tolerance_pct=0.012,
                shoulder_tolerance_pct=0.025,
                min_depth_atr=1.0,
                weight=0.0,
            )
        )

    @cached_property
    def patterns(self) -> PatternService:
        return PatternService(
            feed=self.feed,
            catalog=self.settings.catalog,
            registry=self.patterns_registry,
            timeframe="M15",
            bars=300,
            interval_sec=5.0,
            state_store=self.state,
        )
