"""
Data Provider Interfaces - Common data structures for all providers
"""

from typing import List, Literal, TypedDict, Optional, Protocol
from datetime import datetime
from dataclasses import dataclass

@dataclass
class Candle:
    symbol: str
    ts: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    source: str

@dataclass
class Quote:
    symbol: str
    ts: datetime
    last: float
    bid: Optional[float] = None
    ask: Optional[float] = None
    high: Optional[float] = None  # Daily high
    low: Optional[float] = None   # Daily low
    source: str = ""

@dataclass
class NewsArticle:
    id: str
    symbol: str
    ts: datetime
    headline: str
    summary: str
    url: str
    source: str
    sentiment: Optional[float] = None  # -1 to +1

@dataclass
class SocialPost:
    id: str
    symbol: str
    ts: datetime
    text: str
    score: float
    platform: Literal["reddit", "x", "twitter"]
    url: str
    sentiment: Optional[float] = None

@dataclass
class OptionContract:
    symbol: str
    strike: float
    expiry: datetime
    option_type: Literal["call", "put"]
    last_price: float
    bid: float
    ask: float
    volume: int
    open_interest: int
    implied_volatility: float

@dataclass
class MacroEvent:
    event_id: str
    event_type: str  # "FOMC", "CPI", "NFP", etc.
    release_time: datetime
    description: str
    importance: int  # 1-5
    actual: Optional[float] = None
    forecast: Optional[float] = None
    previous: Optional[float] = None

# Provider Protocols
class MarketDataProvider(Protocol):
    async def get_intraday_candles(
        self, session, symbol: str, start: datetime, end: datetime, interval: str
    ) -> List[Candle]: ...
    
    async def get_latest_quote(self, session, symbol: str) -> Optional[Quote]: ...

class NewsProvider(Protocol):
    async def get_company_news(
        self, session, symbol: str, start: datetime, end: datetime
    ) -> List[NewsArticle]: ...

class SocialProvider(Protocol):
    async def get_posts(
        self, session, symbol: str, start: datetime, end: datetime
    ) -> List[SocialPost]: ...
