"""
Finnhub Provider - News and market data
Based on working curl examples from .env.backup
"""

import aiohttp
import logging
import os
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta, timezone
from .interfaces import MarketDataProvider, Quote, Candle, NewsArticle

logger = logging.getLogger(__name__)

class FinnhubProvider(MarketDataProvider):
    """Finnhub provider - EXACTLY as per working .env.backup examples"""
    
    def __init__(self):
        self.name = "finnhub"
        # Use the working API key from .env.backup
        self.api_key = os.getenv('FINNHUB_API_KEY', 'd461rthr01qieo4sfi0gd461rthr01qieo4sfi10')
        self.base_url = "https://finnhub.io/api/v1"
    
    async def get_latest_quote(self, session, symbol: str) -> Optional[Quote]:
        """Interface method - delegate to get_quote"""
        return await self.get_quote(session, symbol)
    
    async def get_intraday_candles(self, session, symbol: str, start: datetime, 
                                  end: datetime, interval: str) -> List[Candle]:
        """Interface method - delegate to get_candles"""
        return await self.get_candles(session, symbol, start, end, interval)
        
    async def get_candles(self, session: aiohttp.ClientSession, symbol: str, 
                         start: datetime, end: datetime, interval: str = '5m') -> List[Candle]:
        """
        Get candle data from Finnhub
        NOTE: Free tier returns 403 for historical candles - gracefully return empty
        """
        if not self.api_key:
            logger.error("Finnhub API key not found")
            return []
            
        try:
            # Map interval to Finnhub format
            interval_map = {'1m': '1', '5m': '5', '15m': '15', '30m': '30', '1h': '60', '1d': 'D'}
            finnhub_interval = interval_map.get(interval, '5')
            
            url = f"{self.base_url}/stock/candle"
            params = {
                'symbol': symbol,
                'resolution': finnhub_interval,
                'from': int(start.timestamp()),
                'to': int(end.timestamp()),
                'token': self.api_key
            }
            
            logger.info(f"Finnhub Candles API Call: {url}")
            logger.info(f"Finnhub Candles Params: {params}")
            
            async with session.get(url, params=params) as response:
                logger.info(f"Finnhub Candles Response: Status {response.status}")
                
                if response.status == 403:
                    logger.warning("Finnhub free tier doesn't support historical candles - returning empty")
                    return []
                elif response.status == 200:
                    data = await response.json()
                    
                    if data.get('s') == 'ok':
                        candles = []
                        for i in range(len(data['t'])):
                            candle = Candle(
                                symbol=symbol,
                                ts=datetime.fromtimestamp(data['t'][i], tz=timezone.utc),
                                open=float(data['o'][i]),
                                high=float(data['h'][i]),
                                low=float(data['l'][i]),
                                close=float(data['c'][i]),
                                volume=float(data['v'][i]),
                                source='finnhub'
                            )
                            candles.append(candle)
                        
                        logger.info(f"Finnhub: Retrieved {len(candles)} candles for {symbol}")
                        return candles
                    else:
                        logger.warning(f"Finnhub: No data for {symbol}: {data}")
                        return []
                else:
                    error_text = await response.text()
                    logger.error(f"Finnhub API error {response.status}: {error_text}")
                    return []
                    
        except Exception as e:
            logger.error(f"Finnhub candles error: {e}")
            return []
    
    async def get_quote(self, session: aiohttp.ClientSession, symbol: str) -> Optional[Quote]:
        """Get latest quote from Finnhub"""
        if not self.api_key:
            logger.error("Finnhub API key not found")
            return None
            
        try:
            url = f"{self.base_url}/quote"
            params = {
                'symbol': symbol,
                'token': self.api_key
            }
            
            logger.info(f"Finnhub Quote API Call: {url}")
            logger.info(f"Finnhub Quote Params: {params}")
            
            async with session.get(url, params=params) as response:
                logger.info(f"Finnhub Quote Response: Status {response.status}")
                
                if response.status == 200:
                    data = await response.json()
                    
                    # Log raw response
                    logger.info(f"Finnhub Quote Raw Response: {data}")
                    
                    # Check for valid data
                    if 'c' in data and data['c'] > 0:
                        quote = Quote(
                            symbol=symbol,
                            ts=datetime.fromtimestamp(data.get('t', 0), tz=timezone.utc),
                            last=float(data.get('c', 0)),
                            bid=None,  # Not provided by Finnhub quote
                            ask=None,  # Not provided by Finnhub quote
                            source='finnhub'
                        )
                        
                        logger.info(f"Finnhub Quote Success: {symbol} @ ${quote.last} from {quote.source}")
                        return quote
                    else:
                        logger.warning(f"Finnhub: Invalid quote data for {symbol}: {data}")
                        return None
                else:
                    error_text = await response.text()
                    logger.error(f"Finnhub quote API error {response.status}: {error_text}")
                    return None
                    
        except Exception as e:
            logger.error(f"Finnhub quote error: {e}")
            return None
    
    async def get_company_news(self, session: aiohttp.ClientSession, symbol: str, 
                              start: datetime, end: datetime) -> List[NewsArticle]:
        """
        Get company news from Finnhub - Based on working curl example:
        curl -s "https://finnhub.io/api/v1/company-news?symbol=NVDA&from=2025-11-05&to=2025-11-12&token=d461rthr01qieo4sfi0gd461rthr01qieo4sfi10"
        Your test returned 249 articles for NVDA
        """
        if not self.api_key:
            logger.error("Finnhub API key not found")
            return []
            
        try:
            url = f"{self.base_url}/company-news"
            params = {
                'symbol': symbol,
                'from': start.strftime('%Y-%m-%d'),
                'to': end.strftime('%Y-%m-%d'),
                'token': self.api_key
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    articles = []
                    for item in data:
                        article = NewsArticle(
                            id=str(item.get('id', '')),
                            symbol=symbol,
                            ts=datetime.fromtimestamp(item.get('datetime', 0), tz=timezone.utc),
                            headline=item.get('headline', ''),
                            summary=item.get('summary', ''),
                            url=item.get('url', ''),
                            source='finnhub',
                            sentiment=item.get('sentiment', 0.0)  # If provided
                        )
                        articles.append(article)
                    
                    logger.info(f"Finnhub: Retrieved {len(articles)} news articles for {symbol}")
                    return articles
                else:
                    logger.error(f"Finnhub news API error: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Finnhub news error: {e}")
            return []
    
    async def close(self):
        """Close any open connections"""
        pass
