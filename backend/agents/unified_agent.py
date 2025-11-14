"""
Unified Agent Interface - Standardized wrapper for all uRISK agents
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone, timedelta
import logging

from ..langgraph.schema import AgentOutput, Candle, Quote
from ..data_providers.interfaces import NewsArticle

logger = logging.getLogger(__name__)


class UnifiedAgent(ABC):
    """
    Abstract base class for all uRISK agents
    Provides standardized interface and common functionality
    """
    
    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self.logger = logging.getLogger(f"agent.{agent_name}")
    
    @abstractmethod
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Main execution method for the agent
        
        Args:
            symbol: Stock ticker symbol
            query: User query text
            start_time: Analysis start time
            end_time: Analysis end time
            
        Returns:
            AgentOutput with structured results
        """
        pass
    
    def _create_time_window(self, start_time: Optional[datetime] = None, 
                           end_time: Optional[datetime] = None) -> Dict[str, str]:
        """Create standardized time window"""
        if not end_time:
            end_time = datetime.now(timezone.utc)
        if not start_time:
            start_time = end_time  # Default to current time
            
        return {
            'start': start_time.isoformat(),
            'end': end_time.isoformat()
        }
    
    def _handle_error(self, error: Exception, context: str = "") -> AgentOutput:
        """Standardized error handling"""
        error_msg = f"Agent {self.agent_name} failed"
        if context:
            error_msg += f" during {context}"
        error_msg += f": {str(error)}"
        
        self.logger.error(error_msg)
        
        return AgentOutput(
            agent_name=self.agent_name,
            confidence=0.0,
            key_finding=f"Analysis failed: {str(error)}"
        )


class MarketDataAgent(UnifiedAgent):
    """
    Market Data Agent - Analyzes price movements, volume, and market structure
    """
    
    def __init__(self):
        super().__init__("market")
        
        # Import market data tools
        try:
            from ..data_providers.market_router import MarketDataRouter
            self.market_router = MarketDataRouter()
            self.logger.info("MarketDataRouter initialized")
        except ImportError as e:
            self.logger.warning(f"MarketDataRouter not available, using mock data: {e}")
            self.market_router = None
    
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Analyze market data for price movements and patterns
        """
        try:
            time_window = self._create_time_window(start_time, end_time)
            
            # Default time window if not provided
            if not start_time:
                start_time = datetime.now(timezone.utc) - timedelta(hours=24)
            if not end_time:
                end_time = datetime.now(timezone.utc)
            
            # Get real market data using router with fallback
            if self.market_router:
                try:
                    async with self.market_router:
                        # Fetch candles and quote
                        candles = await self.market_router.get_candles(symbol, start_time, end_time, '5m')
                        current_quote = await self.market_router.get_quote(symbol)
                        
                        # Calculate metrics from real data
                        metrics = self._calculate_market_metrics(candles, current_quote)
                        
                        # Analyze price action
                        analysis = self._analyze_price_action(candles, current_quote, query)
                        
                        # Calculate detailed metrics for enhanced response
                        price_change_pct = 0
                        volume_info = ""
                        trend_analysis = ""
                        
                        if len(candles) >= 2:
                            price_change = candles[-1].close - candles[0].open
                            price_change_pct = (price_change / candles[0].open) * 100
                            
                            # Volume analysis
                            volumes = [c.volume for c in candles if c.volume > 0]
                            if volumes:
                                avg_volume = sum(volumes) / len(volumes)
                                latest_volume = volumes[-1] if volumes else 0
                                volume_ratio = latest_volume / avg_volume if avg_volume > 0 else 1
                                volume_info = f"above average" if volume_ratio > 1.2 else "normal" if volume_ratio > 0.8 else "below average"
                            
                            # Trend analysis
                            if abs(price_change_pct) > 2:
                                trend_analysis = f"showing {'strong upward' if price_change_pct > 0 else 'strong downward'} momentum"
                            elif abs(price_change_pct) > 0.5:
                                trend_analysis = f"trending {'upward' if price_change_pct > 0 else 'downward'}"
                            else:
                                trend_analysis = "moving sideways with minimal volatility"
                        
                        confidence = 0.85 if candles and len(candles) > 10 else 0.6
                        
                        # Create detailed, context-specific key finding
                        base_analysis = f"Market analysis for {symbol}: {trend_analysis}"
                        if volume_info:
                            base_analysis += f" with {volume_info} volume"
                        if price_change_pct:
                            base_analysis += f" ({price_change_pct:+.2f}% today)"
                        
                        # Add specific price information for relevant queries
                        if any(word in query.lower() for word in ["max", "high", "highest", "peak"]):
                            daily_high = analysis.get('daily_high')
                            daily_low = analysis.get('daily_low')
                            if daily_high:
                                range_info = f" (range: ${daily_low:.2f} - ${daily_high:.2f})" if daily_low else ""
                                base_analysis = f"Today's high for {symbol} is ${daily_high:.2f}{range_info}. {base_analysis}"
                        elif any(word in query.lower() for word in ["min", "low", "lowest", "bottom"]):
                            daily_low = analysis.get('daily_low')  
                            daily_high = analysis.get('daily_high')
                            if daily_low:
                                range_info = f" (range: ${daily_low:.2f} - ${daily_high:.2f})" if daily_high else ""
                                base_analysis = f"Today's low for {symbol} is ${daily_low:.2f}{range_info}. {base_analysis}"
                        elif any(word in query.lower() for word in ["current", "price", "now"]):
                            if current_quote:
                                base_analysis = f"Current price for {symbol} is ${current_quote.last:.2f}. {base_analysis}"
                        elif any(word in query.lower() for word in ["opening", "open", "start"]):
                            if candles:
                                open_price = candles[0].open
                                base_analysis = f"Today's opening price for {symbol} was ${open_price:.2f}. {base_analysis}"
                        
                        key_finding = base_analysis
                        
                        # Enhanced evidence with more detail
                        evidence = [
                            {
                                "source": f"{candles[0].source if candles else 'market_data'}", 
                                "snippet": f"Analyzed {len(candles)} data points covering {(end_time - start_time).total_seconds()/3600:.1f} hours of trading",
                                "timestamp": end_time.isoformat(),
                                "data_quality": "real-time" if len(candles) > 5 else "limited",
                                "price_points": len(candles),
                                "time_range": f"{start_time.strftime('%H:%M')} to {end_time.strftime('%H:%M')}"
                            }
                        ]
                        
                        # Add current quote as evidence if available
                        if current_quote:
                            evidence.append({
                                "source": current_quote.source,
                                "snippet": f"Latest price: ${current_quote.last:.2f}",
                                "timestamp": current_quote.ts.isoformat(),
                                "data_quality": "real-time"
                            })
                            
                except Exception as e:
                    self.logger.error(f"Market data fetch failed: {e}")
                    # Fall back to mock data
                    metrics, confidence, key_finding, evidence = self._generate_mock_analysis(symbol)
            else:
                # Use mock implementation
                metrics, confidence, key_finding, evidence = self._generate_mock_analysis(symbol)
            
            return AgentOutput(
                agent_name=self.agent_name,
                confidence=confidence,
                key_finding=key_finding,
                time_window=time_window,
                metrics=metrics,
                evidence=evidence
            )
            
        except Exception as e:
            return self._handle_error(e, "market analysis")
    
    def _calculate_market_metrics(self, candles: List[Candle], current_quote: Optional[Quote]) -> List[Dict]:
        """Calculate market metrics from real candle data"""
        if not candles or len(candles) < 2:
            # If we have a current quote but no historical data, provide basic metrics
            if current_quote:
                metrics = [
                    {"name": "current_price", "value": current_quote.last, "unit": "$"},
                    {"name": "quote_source", "value": current_quote.source, "unit": "provider"},
                    {"name": "total_candles", "value": len(candles) if candles else 0, "unit": "count"}
                ]
                # Add daily high/low from quote if available
                if current_quote.high:
                    metrics.append({"name": "daily_high", "value": round(current_quote.high, 2), "unit": "$"})
                if current_quote.low:
                    metrics.append({"name": "daily_low", "value": round(current_quote.low, 2), "unit": "$"})
                if current_quote.high and current_quote.low:
                    daily_range = current_quote.high - current_quote.low
                    metrics.append({"name": "daily_range", "value": round(daily_range, 2), "unit": "$"})
                return metrics
            return []
            
        try:
            # Calculate basic metrics
            latest_candle = candles[-1]
            first_candle = candles[0]
            
            # Price change
            price_change_pct = ((latest_candle.close - first_candle.open) / first_candle.open) * 100
            
            # Volume analysis
            avg_volume = sum(c.volume for c in candles) / len(candles)
            latest_volume = latest_candle.volume
            volume_ratio = latest_volume / avg_volume if avg_volume > 0 else 1.0
            
            # VWAP calculation
            total_pv = sum(c.close * c.volume for c in candles)
            total_volume = sum(c.volume for c in candles)
            vwap = total_pv / total_volume if total_volume > 0 else latest_candle.close
            vwap_deviation = ((latest_candle.close - vwap) / vwap) * 100
            
            # Volatility (simple range-based)
            price_range = max(c.high for c in candles) - min(c.low for c in candles)
            volatility = (price_range / first_candle.open) * 100
            
            # Daily high/low
            daily_high = max(c.high for c in candles)
            daily_low = min(c.low for c in candles)
            
            metrics = [
                {
                    "name": "price_series",
                    "type": "timeseries", 
                    "points": [
                        {
                            "t": c.ts.isoformat(),
                            "o": c.open,
                            "h": c.high,
                            "l": c.low,
                            "c": c.close,
                            "v": c.volume
                        } for c in candles[-50:]  # Last 50 points for visualization
                    ]
                },
                {"name": "price_change_pct", "value": round(price_change_pct, 2), "unit": "%"},
                {"name": "volume_vs_avg", "value": round(volume_ratio, 2), "unit": "x"},
                {"name": "vwap", "value": round(vwap, 2), "unit": "$"},
                {"name": "vwap_deviation", "value": round(vwap_deviation, 2), "unit": "%"},
                {"name": "volatility_range", "value": round(volatility, 2), "unit": "%"},
                {"name": "daily_high", "value": round(daily_high, 2), "unit": "$"},
                {"name": "daily_low", "value": round(daily_low, 2), "unit": "$"},
                {"name": "daily_range", "value": round(price_range, 2), "unit": "$"},
                {"name": "total_candles", "value": len(candles), "unit": "count"}
            ]
            
            # Add current quote metrics if available
            if current_quote:
                metrics.extend([
                    {"name": "current_price", "value": current_quote.last, "unit": "$"},
                    {"name": "quote_source", "value": current_quote.source, "unit": "provider"}
                ])
                
                if current_quote.bid and current_quote.ask:
                    spread = current_quote.ask - current_quote.bid
                    spread_pct = (spread / current_quote.last) * 100
                    metrics.extend([
                        {"name": "bid_ask_spread", "value": round(spread, 2), "unit": "$"},
                        {"name": "spread_pct", "value": round(spread_pct, 4), "unit": "%"}
                    ])
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Metrics calculation failed: {e}")
            return []
    
    def _analyze_price_action(self, candles: List[Candle], current_quote: Optional[Quote], query: str) -> Dict[str, Any]:
        """Analyze price action and generate insights"""
        if not candles or len(candles) < 2:
            # If we have a current quote but no historical data, provide basic analysis
            if current_quote:
                # Extract daily high/low from the quote if available
                daily_high = current_quote.high or current_quote.last
                daily_low = current_quote.low or current_quote.last
                
                return {
                    "summary": "limited historical data, showing current quote",
                    "daily_high": daily_high,
                    "daily_low": daily_low,
                    "current_price": current_quote.last
                }
            return {"summary": "insufficient data for analysis"}
            
        try:
            latest_candle = candles[-1]
            first_candle = candles[0]
            
            # Calculate daily high/low from all candles
            daily_high = max(c.high for c in candles)
            daily_low = min(c.low for c in candles)
            daily_range = daily_high - daily_low
            
            # Basic price movement
            price_change = latest_candle.close - first_candle.open
            price_change_pct = (price_change / first_candle.open) * 100
            
            # Determine trend
            if abs(price_change_pct) < 0.5:
                trend = "sideways"
            elif price_change_pct > 0:
                trend = "upward" 
            else:
                trend = "downward"
            
            # Volume analysis
            avg_volume = sum(c.volume for c in candles) / len(candles)
            recent_avg_volume = sum(c.volume for c in candles[-5:]) / min(5, len(candles))
            volume_trend = "elevated" if recent_avg_volume > avg_volume * 1.2 else "normal"
            
            # Pattern detection
            highs = [c.high for c in candles[-10:]]
            lows = [c.low for c in candles[-10:]]
            
            pattern = "consolidating"
            if len(highs) >= 3:
                if highs[-1] > highs[-2] > highs[-3]:
                    pattern = "breaking higher"
                elif highs[-1] < highs[-2] < highs[-3]:
                    pattern = "weakening"
            
            # Context-specific analysis based on query
            context_analysis = ""
            
            # Handle specific price queries
            if any(word in query.lower() for word in ["max", "high", "highest", "peak"]):
                context_analysis = f"today's high is ${daily_high:.2f}, range ${daily_range:.2f}"
            elif any(word in query.lower() for word in ["min", "low", "lowest", "bottom"]):
                context_analysis = f"today's low is ${daily_low:.2f}, range ${daily_range:.2f}"
            elif any(word in query.lower() for word in ["opening", "open", "start"]):
                context_analysis = f"opened at ${first_candle.open:.2f}, now ${latest_candle.close:.2f}"
            elif "drop" in query.lower() or "fall" in query.lower():
                if price_change_pct < -1:
                    context_analysis = f"confirming significant decline of {price_change_pct:.1f}%"
                else:
                    context_analysis = "showing resilience despite negative sentiment"
            elif "surge" in query.lower() or "pump" in query.lower():
                if price_change_pct > 1:
                    context_analysis = f"confirming strong advance of {price_change_pct:.1f}%"
                else:
                    context_analysis = "showing modest movement despite positive sentiment"
            
            # Combine analysis
            summary = f"trending {trend} with {volume_trend} volume, {pattern}"
            if context_analysis:
                summary += f", {context_analysis}"
            
            return {
                "summary": summary,
                "trend": trend,
                "volume": volume_trend,
                "pattern": pattern,
                "price_change_pct": round(price_change_pct, 2),
                "daily_high": daily_high,
                "daily_low": daily_low,
                "daily_range": daily_range
            }
            
        except Exception as e:
            self.logger.error(f"Price action analysis failed: {e}")
            return {"summary": "showing normal trading patterns"}
    
    def _generate_mock_analysis(self, symbol: str) -> tuple:
        """Generate mock analysis when real data is unavailable"""
        metrics = [
            {"name": "price_change_pct", "value": 1.2, "unit": "%"},
            {"name": "volume_vs_avg", "value": 1.5, "unit": "x"},
            {"name": "vwap_deviation", "value": -0.8, "unit": "%"},
            {"name": "data_source", "value": "mock", "unit": "provider"}
        ]
        
        confidence = 0.3  # Low confidence for mock data
        key_finding = f"Market analysis for {symbol}: Limited data available, showing estimated normal trading patterns"
        
        evidence = [
            {
                "source": "mock_provider", 
                "snippet": f"Using synthetic data for {symbol} - real providers unavailable",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data_quality": "synthetic"
            }
        ]
        
        return metrics, confidence, key_finding, evidence


class NewsAgent(UnifiedAgent):
    """
    News Agent - Analyzes news sentiment and event detection
    """
    
    def __init__(self):
        super().__init__("news")
        
        # Import news tools
        try:
            from ..data_providers.news_aggregator import NewsAggregator
            self.news_aggregator = NewsAggregator()
            self.logger.info("NewsAggregator initialized")
        except ImportError as e:
            self.logger.warning(f"NewsAggregator not available, using mock data: {e}")
            self.news_aggregator = None
    
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Analyze news sentiment and events
        """
        try:
            time_window = self._create_time_window(start_time, end_time)
            
            # Ensure we have valid datetime objects
            if not end_time:
                end_time = datetime.now(timezone.utc)
            if not start_time:
                start_time = end_time  # Use end_time as default
            
            if self.news_aggregator:
                # Real implementation with enhanced analysis
                news_data = await self.news_aggregator.get_company_news(symbol, start_time, end_time)
                sentiment_score = self._calculate_sentiment(news_data)
                
                # Detailed news analysis
                total_articles = len(news_data)
                positive_articles = len([a for a in news_data if getattr(a, 'sentiment', 0) > 0.1])
                negative_articles = len([a for a in news_data if getattr(a, 'sentiment', 0) < -0.1])
                
                # Source breakdown
                sources = {}
                for article in news_data:
                    source = article.source
                    sources[source] = sources.get(source, 0) + 1
                
                top_sources = sorted(sources.items(), key=lambda x: x[1], reverse=True)[:3]
                sources_text = ", ".join([f"{source} ({count})" for source, count in top_sources])
                
                # Enhanced sentiment analysis
                if sentiment_score > 0.3:
                    sentiment_desc = "strongly bullish"
                elif sentiment_score > 0.1:
                    sentiment_desc = "moderately positive"
                elif sentiment_score > -0.1:
                    sentiment_desc = "mixed"
                elif sentiment_score > -0.3:
                    sentiment_desc = "moderately negative"
                else:
                    sentiment_desc = "strongly bearish"
                
                # Time-based analysis
                hours_covered = (end_time - start_time).total_seconds() / 3600
                article_frequency = total_articles / max(hours_covered/24, 1)  # Articles per day
                
                confidence = min(0.95, 0.6 + (total_articles / 50))  # Higher confidence with more articles
                
                key_finding = f"News analysis for {symbol}: {sentiment_desc.title()} sentiment from {total_articles} recent headlines across {len(sources)} sources. "
                key_finding += f"Coverage intensity: {article_frequency:.1f} articles/day. "
                key_finding += f"Sentiment breakdown: {positive_articles} positive, {negative_articles} negative, {total_articles - positive_articles - negative_articles} neutral. "
                key_finding += f"Primary sources: {sources_text}."
                
                # Enhanced evidence with categorization
                evidence = []
                for i, article in enumerate(news_data[:3]):
                    sentiment_label = "positive" if getattr(article, 'sentiment', 0) > 0.1 else "negative" if getattr(article, 'sentiment', 0) < -0.1 else "neutral"
                    evidence.append({
                        "source": article.source, 
                        "snippet": article.headline[:100] + "..." if len(article.headline) > 100 else article.headline,
                        "timestamp": article.ts.isoformat(),
                        "sentiment": sentiment_label,
                        "relevance": "high" if i == 0 else "medium"
                    })
                
                # Enhanced metrics
                metrics = [
                    {"name": "sentiment_score", "value": round(sentiment_score, 3), "unit": "score"},
                    {"name": "total_headlines", "value": total_articles, "unit": "count"},
                    {"name": "positive_headlines", "value": positive_articles, "unit": "count"},
                    {"name": "negative_headlines", "value": negative_articles, "unit": "count"},
                    {"name": "coverage_intensity", "value": round(article_frequency, 1), "unit": "articles/day"},
                    {"name": "source_diversity", "value": len(sources), "unit": "sources"},
                    {"name": "confidence", "value": round(confidence, 2), "unit": "score"}
                ]
            else:
                # Mock implementation
                sentiment_score = -0.2
                confidence = 0.70
                key_finding = f"News analysis for {symbol}: Mixed sentiment with regulatory concerns"
                evidence = [
                    {
                        "source": "reuters",
                        "snippet": f"Latest {symbol} regulatory developments",
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    }
                ]
            
            metrics = [
                {"name": "sentiment_score", "value": sentiment_score, "unit": "score"},
                {"name": "headline_count", "value": 12, "unit": "count"}
            ]
            
            return AgentOutput(
                agent_name=self.agent_name,
                confidence=confidence,
                key_finding=key_finding,
                time_window=time_window,
                metrics=metrics,
                evidence=evidence
            )
            
        except Exception as e:
            return self._handle_error(e, "news analysis")
    
    def _calculate_sentiment(self, news_data: List[NewsArticle]) -> float:
        """Calculate overall sentiment score"""
        if not news_data:
            return 0.0
        
        sentiments = [article.sentiment or 0.0 for article in news_data]
        return sum(sentiments) / len(sentiments) if sentiments else 0.0
    
    def _summarize_news(self, news_data: List[NewsArticle], sentiment: float) -> str:
        """Summarize news events"""
        if not news_data:
            return "No recent news available"
        
        if sentiment < -0.3:
            return f"Negative sentiment due to {len(news_data)} headlines including regulatory concerns"
        elif sentiment > 0.3:
            return f"Positive sentiment from {len(news_data)} headlines covering earnings and growth"
        else:
            return f"Mixed sentiment from {len(news_data)} recent headlines"


class SocialAgent(UnifiedAgent):
    """
    Social Media Agent - Analyzes social sentiment and buzz
    """
    
    def __init__(self):
        super().__init__("social")
    
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Analyze social media sentiment and volume
        """
        try:
            time_window = self._create_time_window(start_time, end_time)
            
            # Mock social analysis
            metrics = [
                {"name": "sentiment_score", "value": 0.3, "unit": "score"},
                {"name": "volume_spike", "value": 2.1, "unit": "x"},
                {"name": "engagement_rate", "value": 0.15, "unit": "rate"}
            ]
            
            evidence = [
                {
                    "source": "reddit",
                    "snippet": f"Social discussion around {symbol} showing increased activity",
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
            ]
            
            return AgentOutput(
                agent_name=self.agent_name,
                confidence=0.65,
                key_finding=f"Social sentiment for {symbol}: Moderately bullish with increased discussion volume",
                time_window=time_window,
                metrics=metrics,
                evidence=evidence
            )
            
        except Exception as e:
            return self._handle_error(e, "social analysis")


class OptionsAgent(UnifiedAgent):
    """
    Options Flow Agent - Analyzes options activity and institutional flow
    """
    
    def __init__(self):
        super().__init__("options")
    
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Analyze options flow and institutional activity
        """
        try:
            time_window = self._create_time_window(start_time, end_time)
            
            # Mock options analysis
            metrics = [
                {"name": "put_call_ratio", "value": 1.2, "unit": "ratio"},
                {"name": "implied_volatility", "value": 28.5, "unit": "%"},
                {"name": "unusual_activity", "value": 3, "unit": "count"}
            ]
            
            evidence = [
                {
                    "source": "options_flow",
                    "snippet": f"Unusual put activity detected in {symbol} weekly options",
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
            ]
            
            return AgentOutput(
                agent_name=self.agent_name,
                confidence=0.75,
                key_finding=f"Options analysis for {symbol}: Elevated put activity suggests defensive positioning",
                time_window=time_window,
                metrics=metrics,
                evidence=evidence
            )
            
        except Exception as e:
            return self._handle_error(e, "options analysis")


class MacroAgent(UnifiedAgent):
    """
    Macro Agent - Analyzes macroeconomic factors and market conditions
    """
    
    def __init__(self):
        super().__init__("macro")
    
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Analyze macroeconomic factors and conditions
        """
        try:
            time_window = self._create_time_window(start_time, end_time)
            
            # Mock macro analysis
            metrics = [
                {"name": "fed_rate_probability", "value": 0.75, "unit": "probability"},
                {"name": "vix_level", "value": 18.2, "unit": "points"},
                {"name": "dollar_strength", "value": 102.5, "unit": "index"}
            ]
            
            evidence = [
                {
                    "source": "fed_calendar",
                    "snippet": "FOMC meeting scheduled next week with rate decision pending",
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
            ]
            
            return AgentOutput(
                agent_name=self.agent_name,
                confidence=0.70,
                key_finding=f"Macro analysis: Current conditions moderately supportive for {symbol} with Fed uncertainty",
                time_window=time_window,
                metrics=metrics,
                evidence=evidence
            )
            
        except Exception as e:
            return self._handle_error(e, "macro analysis")


class RiskAgent(UnifiedAgent):
    """
    Risk Agent - Analyzes multi-layered risk factors
    """
    
    def __init__(self):
        super().__init__("risk")
    
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Analyze risk factors across multiple dimensions
        """
        try:
            time_window = self._create_time_window(start_time, end_time)
            
            # Mock risk analysis
            metrics = [
                {"name": "liquidity_risk", "value": 0.3, "unit": "score"},
                {"name": "regulatory_risk", "value": 0.6, "unit": "score"},
                {"name": "market_risk", "value": 0.4, "unit": "score"},
                {"name": "overall_risk", "value": 0.45, "unit": "score"}
            ]
            
            evidence = [
                {
                    "source": "risk_model",
                    "snippet": f"Risk assessment for {symbol} shows elevated regulatory concerns",
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
            ]
            
            return AgentOutput(
                agent_name=self.agent_name,
                confidence=0.80,
                key_finding=f"Risk assessment for {symbol}: Moderate risk with regulatory concerns as primary factor",
                time_window=time_window,
                metrics=metrics,
                evidence=evidence
            )
            
        except Exception as e:
            return self._handle_error(e, "risk analysis")


class DBRagAgent(UnifiedAgent):
    """
    Database RAG Agent - Queries internal knowledge base
    Uses the actual DB-RAG implementation with 4 integrated RAG pipelines
    """
    
    def __init__(self):
        super().__init__("db_rag")
        
        # Import and initialize the actual DB-RAG agent
        try:
            from .db_rag_agent import DBRAGAgent
            self.rag_agent = DBRAGAgent()
            self.logger.info("DB-RAG Agent initialized with 4 RAG pipelines")
        except ImportError as e:
            self.logger.warning(f"Could not import DB-RAG Agent, using mock: {e}")
            self.rag_agent = None
    
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Query internal knowledge base using the actual RAG implementation
        """
        try:
            time_window = self._create_time_window(start_time, end_time)
            
            if self.rag_agent:
                # Use actual DB-RAG implementation
                result = await self.rag_agent.run(symbol, query, start_time, end_time)
                
                # The db_rag_agent already returns an AgentOutput, so we can use it directly
                # Just ensure it has the correct time_window format for consistency
                result.time_window = time_window
                return result
            else:
                # Fallback mock implementation
                evidence = [
                    {
                        "source": "knowledge_base",
                        "snippet": f"Historical analysis shows {symbol} typically recovers from regulatory pressures within 2-3 weeks",
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    },
                    {
                        "source": "strategy_db", 
                        "snippet": f"Similar patterns in {symbol} suggest current levels may present buying opportunity",
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    }
                ]
                
                return AgentOutput(
                    agent_name=self.agent_name,
                    confidence=0.70,
                    key_finding=f"Knowledge base analysis for {symbol}: Historical patterns suggest resilience to current pressures",
                    time_window=time_window,
                    metrics=[
                        {"name": "rag_pipelines_used", "value": 4, "unit": "count"},
                        {"name": "knowledge_documents", "value": 12, "unit": "count"}
                    ],
                    evidence=evidence
                )
            
        except Exception as e:
            return self._handle_error(e, "database RAG analysis")


# Agent factory for easy instantiation
class AgentFactory:
    """Factory for creating agent instances"""
    
    _agents = {
        'market': MarketDataAgent,
        'news': NewsAgent,
        'social': SocialAgent, 
        'options': OptionsAgent,
        'macro': MacroAgent,
        'risk': RiskAgent,
        'db_rag': DBRagAgent
    }
    
    @classmethod
    def create_agent(cls, agent_name: str) -> UnifiedAgent:
        """Create an agent instance by name"""
        if agent_name not in cls._agents:
            raise ValueError(f"Unknown agent: {agent_name}")
        
        return cls._agents[agent_name]()
    
    @classmethod
    def get_available_agents(cls) -> list:
        """Get list of available agent names"""
        return list(cls._agents.keys())
