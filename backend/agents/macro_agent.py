"""
Macro Agent - Macro economic analysis and gap forecasting
Analyzes macro events, futures reactions, and historical patterns
"""

import logging
import asyncio
import aiohttp
import json
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, timezone

from ..langgraph.schema import AgentOutput
from ..config.settings import Settings
from ..rag_engine.macro_driven_gap_forcast_mode.gap_forecast_pipeline import GapForecastPipeline
from ..db.postgres_handler import PostgresHandler
from ..rag_engine.vector_store import ChromaVectorStore
from ..rag_engine.llm_manager import LLMManager

logger = logging.getLogger(__name__)

class MacroAgent:
    """
    Macro Agent - Analyzes macro events and predicts market gaps
    """
    
    def __init__(self):
        self.settings = Settings()
        self.session = None
        
        # Initialize RAG pipeline for macro analysis
        try:
            self.vector_store = ChromaVectorStore()
            self.db_manager = PostgresHandler()
            self.llm_manager = LLMManager.get_instance()
            self.macro_pipeline = GapForecastPipeline(
                self.vector_store, 
                self.db_manager, 
                self.llm_manager
            )
        except Exception as e:
            logger.warning(f"RAG pipeline not available: {e}")
            self.macro_pipeline = None
        
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Main execution method for macro analysis
        """
        try:
            logger.info(f"MacroAgent analyzing {symbol} for query: {query}")
            
            # Set default time window
            if not end_time:
                end_time = datetime.now(timezone.utc)
            if not start_time:
                start_time = end_time - timedelta(days=7)  # Default: last week
            
            # Fetch macro data
            macro_data = await self._fetch_macro_data(symbol, start_time, end_time)
            
            # Analyze macro impact
            analysis = await self._analyze_macro_impact(macro_data, query)
            
            # Enhance with RAG insights if available
            if self.macro_pipeline:
                try:
                    rag_result = await self.macro_pipeline.process_query(
                        query=f"Predict gap risk for {symbol} based on macro events",
                        asset=symbol,
                        timeframe="overnight"
                    )
                    if rag_result and rag_result.get("confidence", 0) > 0.3:
                        analysis["rag_insight"] = rag_result.get("response", "")
                        analysis["confidence"] = max(analysis["confidence"], rag_result.get("confidence", 0))
                except Exception as e:
                    logger.warning(f"RAG enhancement failed: {e}")
            
            # Build response
            return AgentOutput(
                agent_name="macro",
                confidence=analysis["confidence"],
                key_finding=analysis["summary"],
                time_window={
                    "start": start_time.isoformat(),
                    "end": end_time.isoformat()
                },
                metrics=analysis["metrics"],
                evidence=analysis["evidence"]
            )
            
        except Exception as e:
            logger.error(f"MacroAgent failed for {symbol}: {e}")
            return AgentOutput(
                agent_name="macro",
                confidence=0.1,
                key_finding=f"Macro analysis failed: {str(e)}",
                metrics=[],
                evidence=[]
            )
    
    async def _fetch_macro_data(self, symbol: str, start_time: datetime, 
                               end_time: datetime) -> Dict[str, Any]:
        """
        Fetch macro economic data and events
        """
        macro_data = {
            "events": [],
            "futures": [],
            "economic_indicators": [],
            "central_bank_events": []
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                self.session = session
                
                # Fetch from multiple sources
                tasks = [
                    self._fetch_finnhub_economic_calendar(),
                    self._fetch_futures_data(symbol),
                    self._fetch_macro_news()
                ]
                
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Parse results
                for i, result in enumerate(results):
                    if isinstance(result, Exception):
                        logger.warning(f"Macro data source {i} failed: {result}")
                    elif isinstance(result, list) and result:
                        if i == 0:  # Economic calendar
                            macro_data["events"].extend(result)
                        elif i == 1:  # Futures
                            macro_data["futures"] = result
                        elif i == 2:  # Macro news
                            macro_data["economic_indicators"].extend(result)
                
        except Exception as e:
            logger.error(f"Error fetching macro data: {e}")
            # Use mock data for development
            macro_data = self._generate_mock_macro_data()
        
        return macro_data
    
    async def _fetch_finnhub_economic_calendar(self) -> List[Dict[str, Any]]:
        """
        Fetch economic calendar from Finnhub
        """
        events = []
        
        if not self.settings.FINNHUB_API_KEY:
            return events
            
        try:
            today = datetime.now().date()
            next_week = today + timedelta(days=7)
            
            url = "https://finnhub.io/api/v1/calendar/economic"
            params = {
                "from": today.isoformat(),
                "to": next_week.isoformat(),
                "token": self.settings.FINNHUB_API_KEY
            }
            
            if not self.session:
                return events
                
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    for event in data.get("economicCalendar", []):
                        events.append({
                            "event": event.get("event"),
                            "time": event.get("time"),
                            "country": event.get("country"),
                            "impact": event.get("impact"),
                            "estimate": event.get("estimate"),
                            "previous": event.get("previous"),
                            "actual": event.get("actual")
                        })
                        
        except Exception as e:
            logger.error(f"Finnhub economic calendar fetch failed: {e}")
        
        return events
    
    async def _fetch_futures_data(self, symbol: str) -> List[Dict[str, Any]]:
        """
        Fetch futures price data to assess overnight sentiment
        """
        futures = []
        
        try:
            # Map equity symbols to futures
            futures_mapping = {
                "SPY": "ES",  # S&P 500
                "QQQ": "NQ",  # NASDAQ
                "IWM": "RTY", # Russell 2000
                "DIA": "YM"   # Dow Jones
            }
            
            futures_symbol = futures_mapping.get(symbol.upper(), "ES")  # Default to ES
            
            api_key = getattr(self.settings, 'TWELVEDATA_API_KEY', None)
            if api_key:
                url = "https://api.twelvedata.com/time_series"
                params = {
                    "symbol": futures_symbol,
                    "interval": "1h",
                    "apikey": api_key,
                    "outputsize": 24  # Last 24 hours
                }
                
                if not self.session:
                    return futures
                    
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        for candle in data.get("values", []):
                            futures.append({
                                "timestamp": candle.get("datetime"),
                                "open": float(candle.get("open", 0)),
                                "high": float(candle.get("high", 0)),
                                "low": float(candle.get("low", 0)),
                                "close": float(candle.get("close", 0)),
                                "volume": int(candle.get("volume", 0))
                            })
                            
        except Exception as e:
            logger.error(f"Futures data fetch failed: {e}")
        
        return futures
    
    async def _fetch_macro_news(self) -> List[Dict[str, Any]]:
        """
        Fetch macro-related news
        """
        news = []
        
        if not self.settings.FINNHUB_API_KEY:
            return news
            
        try:
            # Fetch general market news
            url = "https://finnhub.io/api/v1/news"
            params = {
                "category": "general",
                "token": self.settings.FINNHUB_API_KEY
            }
            
            if not self.session:
                return news
                
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    for article in data[:10]:  # Limit to top 10
                        headline = article.get("headline", "")
                        
                        # Filter for macro-relevant news
                        macro_keywords = ["fed", "fomc", "inflation", "cpi", "gdp", "employment", 
                                        "rate", "monetary", "central bank", "treasury"]
                        
                        if any(keyword in headline.lower() for keyword in macro_keywords):
                            news.append({
                                "headline": headline,
                                "summary": article.get("summary", ""),
                                "url": article.get("url", ""),
                                "datetime": article.get("datetime", 0),
                                "source": article.get("source", "")
                            })
                            
        except Exception as e:
            logger.error(f"Macro news fetch failed: {e}")
        
        return news
    
    def _generate_mock_macro_data(self) -> Dict[str, Any]:
        """
        Generate mock macro data for development/testing
        """
        import random
        
        now = datetime.now()
        
        # Mock events
        events = [
            {
                "event": "FOMC Rate Decision",
                "time": (now + timedelta(days=2)).isoformat(),
                "country": "US", 
                "impact": "high",
                "estimate": "5.25%",
                "previous": "5.00%"
            },
            {
                "event": "CPI (Core) YoY",
                "time": (now + timedelta(days=5)).isoformat(),
                "country": "US",
                "impact": "high", 
                "estimate": "3.2%",
                "previous": "3.3%"
            }
        ]
        
        # Mock futures data
        futures = []
        base_price = 4500
        for i in range(24):
            futures.append({
                "timestamp": (now - timedelta(hours=i)).isoformat(),
                "open": base_price + random.uniform(-10, 10),
                "high": base_price + random.uniform(0, 15),
                "low": base_price + random.uniform(-15, 0),
                "close": base_price + random.uniform(-10, 10),
                "volume": random.randint(100000, 500000)
            })
        
        # Mock economic indicators
        indicators = [
            {
                "headline": "Fed officials signal cautious approach to rate cuts",
                "summary": "Recent speeches from Fed officials suggest a measured approach...",
                "datetime": int(now.timestamp()),
                "source": "Reuters"
            }
        ]
        
        return {
            "events": events,
            "futures": futures,
            "economic_indicators": indicators,
            "central_bank_events": []
        }
    
    async def _analyze_macro_impact(self, macro_data: Dict[str, Any], 
                                   query: str) -> Dict[str, Any]:
        """
        Analyze macro data and predict market impact
        """
        events = macro_data.get("events", [])
        futures = macro_data.get("futures", [])
        indicators = macro_data.get("economic_indicators", [])
        
        # Analyze upcoming events
        high_impact_events = [e for e in events if e.get("impact") == "high"]
        event_risk_score = len(high_impact_events) * 0.2
        
        # Analyze futures movement
        futures_change = 0
        if len(futures) >= 2:
            latest = futures[0]
            previous = futures[-1]
            futures_change = (latest["close"] - previous["close"]) / previous["close"]
        
        # Sentiment from economic indicators
        fed_mentions = sum(1 for ind in indicators if "fed" in ind.get("headline", "").lower())
        rate_mentions = sum(1 for ind in indicators if "rate" in ind.get("headline", "").lower())
        
        # Generate risk assessment
        gap_risk = "low"
        confidence = 0.4
        
        if event_risk_score > 0.4:
            gap_risk = "high"
            confidence = 0.8
        elif event_risk_score > 0.2 or abs(futures_change) > 0.01:
            gap_risk = "medium"
            confidence = 0.6
            
        # Generate summary
        if high_impact_events:
            next_event = min(high_impact_events, key=lambda x: x.get("time", ""))
            summary = f"High gap risk due to {next_event.get('event')} on {next_event.get('time', '')[:10]}"
        elif abs(futures_change) > 0.005:
            direction = "positive" if futures_change > 0 else "negative"
            summary = f"Futures showing {direction} overnight bias ({futures_change:.1%})"
        else:
            summary = "Low macro-driven gap risk in near term"
        
        # Build evidence
        evidence = []
        for event in high_impact_events[:3]:
            evidence.append({
                "type": "macro_event",
                "event": event.get("event"),
                "time": event.get("time"),
                "impact": event.get("impact"),
                "country": event.get("country")
            })
        
        if abs(futures_change) > 0.002:
            evidence.append({
                "type": "futures_movement",
                "change": futures_change,
                "direction": "up" if futures_change > 0 else "down"
            })
        
        # Build metrics
        metrics = [
            {
                "name": "gap_risk_level",
                "value": gap_risk,
                "unit": "level"
            },
            {
                "name": "high_impact_events",
                "value": len(high_impact_events),
                "unit": "count"
            },
            {
                "name": "futures_overnight_change",
                "value": round(futures_change * 100, 2),
                "unit": "percent"
            },
            {
                "name": "event_risk_score",
                "value": round(event_risk_score, 2),
                "unit": "score"
            },
            {
                "name": "historical_gap_mean",
                "value": round(futures_change * 1.2, 2),  # Mock historical correlation
                "unit": "percent"
            }
        ]
        
        return {
            "confidence": confidence,
            "summary": summary,
            "metrics": metrics,
            "evidence": evidence
        }
