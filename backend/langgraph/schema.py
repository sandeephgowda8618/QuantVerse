"""
LangGraph Schema Definitions for uRISK Multi-Agent System
Unified data models for all agents and orchestration
"""

from typing import Dict, List, Optional, Any, Literal, Union
from datetime import datetime, timezone
from pydantic import BaseModel, Field
from dataclasses import dataclass

@dataclass
class AgentOutput:
    """Unified output schema for all 7 agents"""
    agent_name: str                    # "market", "news", "social", "options", "macro", "risk", "db_rag"
    confidence: float                  # 0.0-1.0
    key_finding: str                   # 1-2 line summary
    time_window: Optional[Dict[str, str]] = None  # start/end timestamps
    metrics: Optional[List[Dict]] = None         # For charts/visualizations
    evidence: Optional[List[Dict]] = None        # Source links/references
    
    def __post_init__(self):
        if self.metrics is None:
            self.metrics = []
        if self.evidence is None:
            self.evidence = []

class OrchestratorState(BaseModel):
    """LangGraph state for the entire orchestration pipeline"""
    # Input
    query_text: str
    symbol: Optional[str] = None
    asset_class: Optional[str] = None
    start_ts: Optional[datetime] = None
    end_ts: Optional[datetime] = None
    user_id: Optional[str] = "cli_user"
    session_id: Optional[str] = None
    
    # Agent Selection
    agents_to_run: List[str] = Field(default_factory=list)  # ["market", "news", "social", ...]
    
    # Agent Outputs
    agent_outputs: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Fusion Results
    attribution: Optional[Dict[str, float]] = None
    contradictions: List[str] = Field(default_factory=list)
    fusion_summary: Optional[str] = None
    overall_confidence: Optional[float] = None
    
    # Final Output
    final_answer: Optional[Dict[str, Any]] = None
    
    class Config:
        arbitrary_types_allowed = True
    
    class Config:
        arbitrary_types_allowed = True

class AnalyzeRequest(BaseModel):
    """Request schema for /urisk/analyze endpoint"""
    query: str
    ticker: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    user_id: Optional[str] = "cli_user"
    session_id: Optional[str] = None
    agents_override: Optional[List[str]] = None  # Force specific agents

class UnifiedResponse(BaseModel):
    """Unified response schema from the orchestrator"""
    # Natural language fields
    summary: str = Field(default="Analysis complete")
    analysis: str = Field(default="")
    key_findings: List[str] = Field(default_factory=list)
    risk_assessment: str = Field(default="")
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    confidence_explanation: str = Field(default="")
    
    # Structured data
    data_sources: List[str] = Field(default_factory=list)
    agents_used: List[str] = Field(default_factory=list)
    contradictions: List[str] = Field(default_factory=list)
    execution_time: float = Field(default=0.0)
    raw_agent_data: List[Dict[str, Any]] = Field(default_factory=list)
    attribution: Dict[str, float] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    # Legacy support for old format
    natural_language: Optional[Dict[str, Any]] = None
    structured: Optional[Dict[str, Any]] = None

# Data Provider Interfaces
class Candle(BaseModel):
    symbol: str
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    source: str

class Quote(BaseModel):
    symbol: str
    ts: datetime
    last: float
    bid: Optional[float] = None
    ask: Optional[float] = None
    high: Optional[float] = None  # Daily high
    low: Optional[float] = None   # Daily low
    source: str

class NewsArticle(BaseModel):
    id: str
    symbol: str
    ts: datetime
    headline: str
    summary: Optional[str] = None
    url: str
    source: str
    sentiment: Optional[float] = None

class SocialPost(BaseModel):
    id: str
    symbol: str
    ts: datetime
    text: str
    sentiment_score: float
    platform: Literal["reddit", "twitter", "x"]
    url: str
    engagement: Optional[int] = None

# Agent-Specific Schemas
class MarketMetrics(BaseModel):
    price_series: List[Dict] = Field(default_factory=list)
    vwap_deviation: Optional[float] = None
    volume_spike_factor: Optional[float] = None
    orderbook_imbalance: Optional[float] = None
    options_put_call_ratio: Optional[float] = None

class NewsMetrics(BaseModel):
    headline_count: int = 0
    average_sentiment: float = 0.0
    sentiment_distribution: Dict[str, int] = Field(default_factory=dict)

class SocialMetrics(BaseModel):
    sentiment_timeseries: List[Dict] = Field(default_factory=list)
    social_volume_spike_factor: float = 1.0
    platform_breakdown: Dict[str, int] = Field(default_factory=dict)

class OptionsMetrics(BaseModel):
    put_call_ratio: Optional[float] = None
    iv_percentile: Optional[float] = None
    oi_matrix: Optional[Dict] = None
    unusual_activity_score: Optional[float] = None

class MacroMetrics(BaseModel):
    futures_move: Optional[float] = None
    historical_gap_mean: Optional[float] = None
    event_similarity_score: Optional[float] = None

class RiskMetrics(BaseModel):
    liquidity_risk_score: float = 0.5
    regulatory_risk_score: float = 0.5
    counterparty_risk_score: float = 0.5
    fx_risk_score: float = 0.5
    infra_risk_score: float = 0.5
    overall_risk_score: Optional[float] = None

# CLI Specific
class CLICommand(BaseModel):
    command: str
    args: List[str] = Field(default_factory=list)
    flags: Dict[str, Any] = Field(default_factory=dict)

class SessionState(BaseModel):
    user_id: str
    session_id: str
    current_symbol: Optional[str] = None
    conversation_history: List[Dict] = Field(default_factory=list)
    preferences: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
