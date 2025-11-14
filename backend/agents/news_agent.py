"""
News Agent - Real-time news analysis and sentiment detection
Fetches headlines, sentiment, and event detection from Finnhub, Polygon, Google News
"""

import logging
import asyncio
import aiohttp
import feedparser
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, timezone
import re
from urllib.parse import urlencode

from ..langgraph.schema import AgentOutput
from ..config.settings import Settings

logger = logging.getLogger(__name__)

class NewsAgent:
    """
    News Agent - Fetches and analyzes real-time news and sentiment
    """
    
    def __init__(self):
        self.settings = Settings()
        self.session = None
        
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Main execution method for news analysis
        """
        try:
            logger.info(f"NewsAgent analyzing {symbol} for query: {query}")
            
            # Set default time window
            if not end_time:
                end_time = datetime.now(timezone.utc)
            if not start_time:
                start_time = end_time - timedelta(days=1)  # Default: last 24 hours
            
            # Fetch news data
            news_data = await self._fetch_news_data(symbol, start_time, end_time)
            
            # Analyze sentiment and events
            analysis = await self._analyze_news(news_data, query)
            
            # Build response
            return AgentOutput(
                agent_name="news",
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
            logger.error(f"NewsAgent failed for {symbol}: {e}")
            return AgentOutput(
                agent_name="news",
                confidence=0.1,
                key_finding=f"News analysis failed: {str(e)}",
                metrics=[],
                evidence=[]
            )
    
    async def _fetch_news_data(self, symbol: str, start_time: datetime, 
                              end_time: datetime) -> Dict[str, Any]:
        """
        Fetch news from multiple sources
        """
        news_data = {
            "headlines": [],
            "sentiment_scores": [],
            "sources": []
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                self.session = session
                
                # Fetch from multiple sources
                tasks = [
                    self._fetch_finnhub_news(symbol, start_time, end_time),
                    self._fetch_polygon_news(symbol, start_time, end_time),
                    self._fetch_google_news(symbol)
                ]
                
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Combine results
                for result in results:
                    if isinstance(result, list) and result:
                        news_data["headlines"].extend(result)
                
                logger.info(f"Fetched {len(news_data['headlines'])} news articles for {symbol}")
                
        except Exception as e:
            logger.error(f"Error fetching news data for {symbol}: {e}")
        
        return news_data
    
    async def _fetch_finnhub_news(self, symbol: str, start_time: datetime, 
                                 end_time: datetime) -> List[Dict]:
        """
        Fetch news from Finnhub API
        """
        try:
            api_key = self.settings.FINNHUB_API_KEY
            if not api_key or api_key == "your_finnhub_api_key":
                logger.warning("Finnhub API key not configured")
                return []
            
            # Convert to unix timestamps
            from_ts = int(start_time.timestamp())
            to_ts = int(end_time.timestamp())
            
            url = f"https://finnhub.io/api/v1/company-news"
            params = {
                "symbol": symbol,
                "from": str(from_ts),
                "to": str(to_ts),
                "token": api_key
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    articles = []
                    for item in data:
                        articles.append({
                            "id": str(item.get("id", "")),
                            "symbol": symbol,
                            "timestamp": datetime.fromtimestamp(item.get("datetime", 0), tz=timezone.utc),
                            "headline": item.get("headline", ""),
                            "summary": item.get("summary", ""),
                            "url": item.get("url", ""),
                            "source": item.get("source", "finnhub"),
                            "sentiment": self._analyze_sentiment(item.get("headline", ""))
                        })
                    
                    logger.info(f"Fetched {len(articles)} articles from Finnhub")
                    return articles
                else:
                    logger.warning(f"Finnhub API error: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Finnhub news fetch failed: {e}")
            return []
    
    async def _fetch_polygon_news(self, symbol: str, start_time: datetime, 
                                 end_time: datetime) -> List[Dict]:
        """
        Fetch news from Polygon API
        """
        try:
            api_key = self.settings.POLYGON_API_KEY
            if not api_key or api_key == "your_polygon_api_key":
                logger.warning("Polygon API key not configured")
                return []
            
            url = f"https://api.polygon.io/v2/reference/news"
            params = {
                "ticker": symbol,
                "published_utc.gte": start_time.strftime("%Y-%m-%d"),
                "published_utc.lt": end_time.strftime("%Y-%m-%d"),
                "order": "desc",
                "limit": 50,
                "apikey": api_key
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    articles = []
                    for item in data.get("results", []):
                        pub_date = item.get("published_utc", "")
                        if pub_date:
                            timestamp = datetime.fromisoformat(pub_date.replace("Z", "+00:00"))
                        else:
                            timestamp = datetime.now(timezone.utc)
                            
                        articles.append({
                            "id": item.get("id", ""),
                            "symbol": symbol,
                            "timestamp": timestamp,
                            "headline": item.get("title", ""),
                            "summary": item.get("description", ""),
                            "url": item.get("article_url", ""),
                            "source": item.get("publisher", {}).get("name", "polygon"),
                            "sentiment": self._analyze_sentiment(item.get("title", ""))
                        })
                    
                    logger.info(f"Fetched {len(articles)} articles from Polygon")
                    return articles
                else:
                    logger.warning(f"Polygon API error: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Polygon news fetch failed: {e}")
            return []
    
    async def _fetch_google_news(self, symbol: str) -> List[Dict]:
        """
        Fetch news from Google News RSS (fallback)
        """
        try:
            # Get company name for better search
            company_name = self._get_company_name(symbol)
            search_term = f"{company_name} stock"
            
            url = f"https://news.google.com/rss/search?q={search_term}&hl=en-US&gl=US&ceid=US:en"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    content = await response.text()
                    
                    # Parse RSS feed
                    feed = feedparser.parse(content)
                    
                    articles = []
                    for entry in feed.entries[:10]:  # Limit to 10 articles
                        # Parse published date
                        try:
                            timestamp = datetime.strptime(entry.published, "%a, %d %b %Y %H:%M:%S %Z")
                            timestamp = timestamp.replace(tzinfo=timezone.utc)
                        except:
                            timestamp = datetime.now(timezone.utc)
                        
                        articles.append({
                            "id": entry.get("id", ""),
                            "symbol": symbol,
                            "timestamp": timestamp,
                            "headline": entry.get("title", ""),
                            "summary": entry.get("summary", ""),
                            "url": entry.get("link", ""),
                            "source": entry.get("source", {}).get("title", "google_news"),
                            "sentiment": self._analyze_sentiment(entry.get("title", ""))
                        })
                    
                    logger.info(f"Fetched {len(articles)} articles from Google News")
                    return articles
                else:
                    logger.warning(f"Google News fetch error: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Google News fetch failed: {e}")
            return []
    
    def _get_company_name(self, symbol: str) -> str:
        """
        Get company name for symbol (simplified mapping)
        """
        company_map = {
            "AAPL": "Apple",
            "GOOGL": "Google",
            "AMZN": "Amazon", 
            "MSFT": "Microsoft",
            "TSLA": "Tesla",
            "META": "Meta",
            "NVDA": "NVIDIA",
            "AMD": "Advanced Micro Devices",
            "NFLX": "Netflix",
            "SPY": "S&P 500"
        }
        return company_map.get(symbol.upper(), symbol)
    
    def _analyze_sentiment(self, text: str) -> float:
        """
        Simple sentiment analysis (can be enhanced with ML models)
        """
        if not text:
            return 0.0
        
        text_lower = text.lower()
        
        # Positive words
        positive_words = [
            "up", "rise", "gain", "growth", "profit", "bull", "buy", "strong", 
            "beat", "exceed", "outperform", "positive", "upgrade", "rally",
            "surge", "boost", "advance", "record", "breakthrough"
        ]
        
        # Negative words
        negative_words = [
            "down", "fall", "drop", "decline", "loss", "bear", "sell", "weak",
            "miss", "below", "underperform", "negative", "downgrade", "crash",
            "plunge", "sink", "concern", "warning", "risk", "probe", "investigate"
        ]
        
        positive_count = sum(1 for word in positive_words if word in text_lower)
        negative_count = sum(1 for word in negative_words if word in text_lower)
        
        if positive_count + negative_count == 0:
            return 0.0
        
        # Return sentiment score between -1 and 1
        sentiment = (positive_count - negative_count) / (positive_count + negative_count)
        return max(-1.0, min(1.0, sentiment))
    
    async def _analyze_news(self, news_data: Dict[str, Any], query: str) -> Dict[str, Any]:
        """
        Analyze news sentiment and generate insights
        """
        headlines = news_data["headlines"]
        
        if not headlines:
            return {
                "confidence": 0.1,
                "summary": "No recent news found for analysis",
                "metrics": [],
                "evidence": []
            }
        
        # Sort by timestamp
        headlines.sort(key=lambda x: x.get("timestamp", datetime.min), reverse=True)
        
        # Calculate metrics
        sentiments = [h.get("sentiment", 0) for h in headlines]
        avg_sentiment = sum(sentiments) / len(sentiments) if sentiments else 0
        
        # Categorize news
        positive_news = [h for h in headlines if h.get("sentiment", 0) > 0.2]
        negative_news = [h for h in headlines if h.get("sentiment", 0) < -0.2]
        neutral_news = [h for h in headlines if -0.2 <= h.get("sentiment", 0) <= 0.2]
        
        # Generate summary
        summary = self._generate_news_summary(avg_sentiment, len(headlines), 
                                            len(positive_news), len(negative_news))
        
        # Confidence based on data quality
        confidence = min(0.9, 0.4 + (len(headlines) / 20) * 0.3 + 
                        (abs(avg_sentiment) * 0.3))
        
        # Prepare metrics
        metrics = [
            {
                "name": "headline_count",
                "type": "scalar",
                "value": len(headlines),
                "unit": "count"
            },
            {
                "name": "average_sentiment",
                "type": "scalar",
                "value": round(avg_sentiment, 3),
                "unit": "score"
            },
            {
                "name": "positive_news_count",
                "type": "scalar",
                "value": len(positive_news),
                "unit": "count"
            },
            {
                "name": "negative_news_count",
                "type": "scalar",
                "value": len(negative_news),
                "unit": "count"
            }
        ]
        
        # Evidence - top headlines
        evidence = []
        for headline in headlines[:3]:  # Top 3 headlines
            evidence.append({
                "type": "headline",
                "source": headline.get("source", "unknown"),
                "timestamp": headline.get("timestamp", datetime.now()).isoformat(),
                "title": headline.get("headline", ""),
                "url": headline.get("url", ""),
                "sentiment": headline.get("sentiment", 0)
            })
        
        return {
            "confidence": confidence,
            "summary": summary,
            "metrics": metrics,
            "evidence": evidence
        }
    
    def _generate_news_summary(self, avg_sentiment: float, total_count: int,
                              positive_count: int, negative_count: int) -> str:
        """
        Generate human-readable news summary
        """
        sentiment_desc = "neutral"
        if avg_sentiment > 0.3:
            sentiment_desc = "strongly positive"
        elif avg_sentiment > 0.1:
            sentiment_desc = "positive"
        elif avg_sentiment < -0.3:
            sentiment_desc = "strongly negative"
        elif avg_sentiment < -0.1:
            sentiment_desc = "negative"
        
        return (f"Found {total_count} recent headlines with {sentiment_desc} sentiment "
               f"(avg: {avg_sentiment:+.2f}). {positive_count} positive, "
               f"{negative_count} negative stories detected.")
