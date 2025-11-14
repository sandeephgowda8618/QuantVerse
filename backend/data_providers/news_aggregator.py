"""
News Aggregator - Multi-source news collection with sentiment analysis
Supports: Finnhub, Polygon, Google News RSS, Alpha Vantage
"""

import logging
import asyncio
import aiohttp
import feedparser
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta, timezone
import re
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

from .interfaces import NewsArticle
from ..config.settings import Settings

logger = logging.getLogger(__name__)

class NewsAggregator:
    """
    Multi-source news aggregation with intelligent fallback
    """
    
    def __init__(self):
        self.settings = Settings()
        
    async def get_company_news(self, symbol: str, start: datetime, end: datetime) -> List[NewsArticle]:
        """
        Fetch news from all available sources
        """
        articles = []
        
        try:
            async with aiohttp.ClientSession() as session:
                # Gather from all sources in parallel
                tasks = [
                    self._fetch_finnhub_news(session, symbol, start, end),
                    self._fetch_polygon_news(session, symbol, start, end), 
                    self._fetch_google_news_rss(session, symbol),
                    self._fetch_alpha_vantage_news(session, symbol)
                ]
                
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Combine results
                for result in results:
                    if isinstance(result, list):
                        articles.extend(result)
                    elif isinstance(result, Exception):
                        logger.warning(f"News source failed: {result}")
                
                # Deduplicate and filter by timeframe
                articles = self._deduplicate_articles(articles)
                articles = [a for a in articles if start <= a.ts <= end]
                
                # Add sentiment analysis
                articles = await self._add_sentiment_analysis(articles)
                
                logger.info(f"Aggregated {len(articles)} news articles for {symbol}")
                return articles
                
        except Exception as e:
            logger.error(f"News aggregation failed for {symbol}: {e}")
            return []
    
    async def _fetch_finnhub_news(self, session: aiohttp.ClientSession, 
                                  symbol: str, start: datetime, end: datetime) -> List[NewsArticle]:
        """
        Fetch news from Finnhub API
        """
        if not self.settings.FINNHUB_API_KEY:
            return []
            
        try:
            params = {
                'symbol': symbol,
                'from': start.strftime('%Y-%m-%d'),
                'to': end.strftime('%Y-%m-%d'),
                'token': self.settings.FINNHUB_API_KEY
            }
            
            url = f"https://finnhub.io/api/v1/company-news"
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    articles = []
                    for item in data:
                        try:
                            articles.append(NewsArticle(
                                id=f"finnhub_{item['id']}",
                                symbol=symbol,
                                ts=datetime.fromtimestamp(item['datetime'], tz=timezone.utc),
                                headline=item['headline'],
                                summary=item.get('summary', ''),
                                url=item['url'],
                                source='finnhub'
                            ))
                        except (KeyError, ValueError) as e:
                            logger.warning(f"Skipped malformed Finnhub article: {e}")
                            continue
                    
                    return articles
                else:
                    logger.warning(f"Finnhub API error: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Finnhub news fetch failed: {e}")
            return []
    
    async def _fetch_polygon_news(self, session: aiohttp.ClientSession,
                                 symbol: str, start: datetime, end: datetime) -> List[NewsArticle]:
        """
        Fetch news from Polygon API
        """
        if not self.settings.POLYGON_API_KEY:
            return []
            
        try:
            params = {
                'ticker': symbol,
                'published_utc.gte': start.strftime('%Y-%m-%d'),
                'published_utc.lte': end.strftime('%Y-%m-%d'),
                'limit': 100,
                'apikey': self.settings.POLYGON_API_KEY
            }
            
            url = "https://api.polygon.io/v2/reference/news"
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    articles = []
                    for item in data.get('results', []):
                        try:
                            articles.append(NewsArticle(
                                id=f"polygon_{item['id']}",
                                symbol=symbol,
                                ts=datetime.fromisoformat(item['published_utc'].replace('Z', '+00:00')),
                                headline=item['title'],
                                summary=item.get('description', ''),
                                url=item['article_url'],
                                source='polygon'
                            ))
                        except (KeyError, ValueError) as e:
                            logger.warning(f"Skipped malformed Polygon article: {e}")
                            continue
                    
                    return articles
                else:
                    logger.warning(f"Polygon API error: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Polygon news fetch failed: {e}")
            return []
    
    async def _fetch_google_news_rss(self, session: aiohttp.ClientSession, 
                                   symbol: str) -> List[NewsArticle]:
        """
        Fetch news from Google News RSS
        """
        try:
            # Get company name mapping
            company_name = self._get_company_name(symbol)
            query = f"{company_name} stock OR {symbol}"
            
            url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
            
            async with session.get(url) as response:
                if response.status == 200:
                    content = await response.text()
                    
                    # Parse RSS feed
                    feed = feedparser.parse(content)
                    
                    articles = []
                    for entry in feed.entries[:20]:  # Limit to 20 recent articles
                        try:
                            # Parse published date - handle struct_time properly
                            pub_date = datetime.now(timezone.utc)  # Default fallback
                            
                            if hasattr(entry, 'published_parsed') and entry.published_parsed:
                                try:
                                    # Convert struct_time to datetime
                                    import time
                                    from typing import cast
                                    parsed_time = entry.published_parsed
                                    # Check if it's actually a struct_time object
                                    if hasattr(parsed_time, 'tm_year') and hasattr(parsed_time, 'tm_mon'):
                                        # Type cast to satisfy type checker
                                        timestamp = time.mktime(cast(time.struct_time, parsed_time))
                                        pub_date = datetime.fromtimestamp(timestamp, tz=timezone.utc)
                                except (AttributeError, TypeError, ValueError, OSError) as e:
                                    logger.warning(f"Failed to parse published_parsed: {e}")
                            elif hasattr(entry, 'published') and entry.published:
                                try:
                                    # Try to parse the published string directly
                                    from dateutil import parser
                                    if isinstance(entry.published, str):
                                        pub_date = parser.parse(entry.published)
                                        if pub_date.tzinfo is None:
                                            pub_date = pub_date.replace(tzinfo=timezone.utc)
                                except Exception as e:
                                    logger.warning(f"Failed to parse published string: {e}")
                            
                            # Validate required fields
                            headline = getattr(entry, 'title', '')
                            link = getattr(entry, 'link', '')
                            summary = getattr(entry, 'summary', '')
                            
                            if not headline or not link:
                                logger.warning("Skipping entry with missing title or link")
                                continue
                            
                            articles.append(NewsArticle(
                                id=f"google_{hash(link)}",
                                symbol=symbol,
                                ts=pub_date,
                                headline=headline,
                                summary=summary,
                                url=link,
                                source='google_news'
                            ))
                        except Exception as e:
                            logger.warning(f"Skipped malformed Google News article: {e}")
                            continue
                    
                    return articles
                else:
                    logger.warning(f"Google News RSS error: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Google News RSS fetch failed: {e}")
            return []
    
    async def _fetch_alpha_vantage_news(self, session: aiohttp.ClientSession,
                                      symbol: str) -> List[NewsArticle]:
        """
        Fetch news from Alpha Vantage (fallback)
        """
        if not hasattr(self.settings, 'ALPHA_VANTAGE_API_KEY') or not self.settings.ALPHA_VANTAGE_API_KEY:
            return []
            
        try:
            params = {
                'function': 'NEWS_SENTIMENT',
                'tickers': symbol,
                'limit': 50,
                'apikey': self.settings.ALPHA_VANTAGE_API_KEY
            }
            
            url = "https://www.alphavantage.co/query"
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    articles = []
                    for item in data.get('feed', []):
                        try:
                            # Parse timestamp
                            ts_str = item.get('time_published', '')
                            ts = datetime.strptime(ts_str, '%Y%m%dT%H%M%S').replace(tzinfo=timezone.utc)
                            
                            articles.append(NewsArticle(
                                id=f"alphav_{hash(item['url'])}",
                                symbol=symbol,
                                ts=ts,
                                headline=item['title'],
                                summary=item.get('summary', ''),
                                url=item['url'],
                                source='alpha_vantage',
                                sentiment=float(item.get('overall_sentiment_score', 0))
                            ))
                        except (KeyError, ValueError) as e:
                            logger.warning(f"Skipped malformed Alpha Vantage article: {e}")
                            continue
                    
                    return articles
                else:
                    logger.warning(f"Alpha Vantage API error: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Alpha Vantage news fetch failed: {e}")
            return []
    
    def _deduplicate_articles(self, articles: List[NewsArticle]) -> List[NewsArticle]:
        """
        Remove duplicate articles based on URL and headline similarity
        """
        seen_urls = set()
        seen_headlines = set()
        unique_articles = []
        
        for article in articles:
            # Check URL duplication
            if article.url in seen_urls:
                continue
                
            # Check headline similarity (simple approach)
            headline_key = re.sub(r'[^\w\s]', '', article.headline.lower())
            if headline_key in seen_headlines:
                continue
                
            seen_urls.add(article.url)
            seen_headlines.add(headline_key)
            unique_articles.append(article)
        
        return unique_articles
    
    async def _add_sentiment_analysis(self, articles: List[NewsArticle]) -> List[NewsArticle]:
        """
        Add sentiment analysis to articles that don't have it
        """
        for article in articles:
            if article.sentiment is None:
                # Simple keyword-based sentiment (can be replaced with ML model)
                sentiment = self._simple_sentiment_analysis(article.headline + " " + article.summary)
                article.sentiment = sentiment
        
        return articles
    
    def _simple_sentiment_analysis(self, text: str) -> float:
        """
        Simple keyword-based sentiment analysis
        Returns float between -1 (negative) and +1 (positive)
        """
        positive_words = ['gain', 'gains', 'up', 'rise', 'rises', 'bull', 'bullish', 'beat', 'beats', 'strong', 'buy', 'upgrade', 'positive']
        negative_words = ['drop', 'drops', 'fall', 'falls', 'bear', 'bearish', 'miss', 'misses', 'weak', 'sell', 'downgrade', 'negative', 'loss', 'losses']
        
        text_lower = text.lower()
        
        positive_score = sum(1 for word in positive_words if word in text_lower)
        negative_score = sum(1 for word in negative_words if word in text_lower)
        
        total_score = positive_score + negative_score
        if total_score == 0:
            return 0.0
            
        sentiment = (positive_score - negative_score) / total_score
        return max(-1.0, min(1.0, sentiment))
    
    def _get_company_name(self, symbol: str) -> str:
        """
        Get company name from symbol (simple mapping)
        """
        symbol_to_name = {
            'AAPL': 'Apple',
            'GOOGL': 'Google',
            'GOOG': 'Google', 
            'MSFT': 'Microsoft',
            'TSLA': 'Tesla',
            'AMZN': 'Amazon',
            'META': 'Meta',
            'NVDA': 'NVIDIA',
            'NFLX': 'Netflix',
            'AMD': 'AMD'
        }
        return symbol_to_name.get(symbol.upper(), symbol)
