"""Multi-Agent Trading Intelligence Package (inspired by TauricResearch/TradingAgents and virattt/ai-hedge-fund)."""

from velarbot.ai_agents.trading_agents import (
    AdversarialDebateEngine,
    AgentConsensusVerdict,
    MacroAnalystAgent,
    PropFirmGuardian,
    SentimentNewsAgent,
    TechnicalAnalystAgent,
)

__all__ = [
    "MacroAnalystAgent",
    "TechnicalAnalystAgent",
    "SentimentNewsAgent",
    "AdversarialDebateEngine",
    "PropFirmGuardian",
    "AgentConsensusVerdict",
]
