"""
Yahoo Finance Provider - Emergency fallback for market data
Uses chart API for quotes since quote API requires authentication
"""

import aiohttp
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta, timezone
import yfinance as yf
from .interfaces import MarketDataProvider, Quote, Candle

logger = logging.getLogger(__name__)

class YahooProvider(MarketDataProvider):
    """Yahoo Finance provider as emergency fallback"""
    
    def __init__(self):
        self.name = "yahoo"
        self.base_url = "https://query1.finance.yahoo.com"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
    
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
        Get candle data from Yahoo Finance using chart API
        Based on your successful test: Chart API works, returns 35 valid closes
        """
        try:
            # Use chart API which works without authentication
            url = f"{self.base_url}/v8/finance/chart/{symbol}"
            params = {
                'interval': interval,
                'range': '1d'  # Use range instead of dates for reliability
            }
            
            logger.info(f"Yahoo Candles API Call: {url}")
            logger.info(f"Yahoo Candles Params: {params}")
            
            async with session.get(url, headers=self.headers, params=params) as response:
                logger.info(f"Yahoo Candles Response: Status {response.status}")
                
                if response.status == 200:
                    data = await response.json()
                    
                    if 'chart' in data and data['chart']['result']:
                        chart = data['chart']['result'][0]
                        logger.info(f"Yahoo Candles Chart Keys: {list(chart.keys())}")
                        
                        if 'indicators' in chart and 'timestamp' in chart:
                            indicators = chart['indicators']['quote'][0]
                            timestamps = chart['timestamp']
                            
                            closes = indicators['close']
                            opens = indicators['open']
                            highs = indicators['high']
                            lows = indicators['low']
                            volumes = indicators['volume']
                            
                            candles = []
                            for i in range(len(timestamps)):
                                # Skip None values
                                if (closes[i] is not None and opens[i] is not None and 
                                    highs[i] is not None and lows[i] is not None):
                                    
                                    ts = datetime.fromtimestamp(timestamps[i], tz=timezone.utc)
                                    
                                    # Filter by time range
                                    if start <= ts <= end:
                                        candle = Candle(
                                            symbol=symbol,
                                            ts=ts,
                                            open=float(opens[i]),
                                            high=float(highs[i]),
                                            low=float(lows[i]),
                                            close=float(closes[i]),
                                            volume=float(volumes[i]) if volumes[i] is not None else 0,
                                            source=self.name
                                        )
                                        candles.append(candle)
                            
                            logger.info(f"Yahoo Candles Success: Retrieved {len(candles)} candles for {symbol}")
                            return candles
                        else:
                            logger.warning(f"Yahoo: Missing indicators/timestamp for {symbol}")
                            return []
                    else:
                        logger.warning(f"Yahoo: No chart data for {symbol}")
                        return []
                else:
                    error_text = await response.text()
                    logger.error(f"Yahoo chart API error {response.status}: {error_text[:200]}")
                    return []
            
        except Exception as e:
            logger.error(f"Yahoo candles error: {e}")
            return []
    
    async def get_quote(self, session: aiohttp.ClientSession, symbol: str) -> Optional[Quote]:
        """
        Get latest quote from Yahoo Finance using chart API
        Quote API returns 401, but chart API works and provides latest price
        """
        try:
            # Use chart API to get latest price
            url = f"{self.base_url}/v8/finance/chart/{symbol}"
            params = {
                'interval': '1m',
                'range': '1d'
            }
            
            logger.info(f"Yahoo Quote API Call: {url}")
            logger.info(f"Yahoo Quote Params: {params}")
            
            async with session.get(url, headers=self.headers, params=params) as response:
                logger.info(f"Yahoo Quote Response: Status {response.status}")
                
                if response.status == 200:
                    data = await response.json()
                    
                    if 'chart' in data and data['chart']['result']:
                        chart = data['chart']['result'][0]
                        meta = chart.get('meta', {})
                        
                        # Get latest price from meta or indicators
                        latest_price = meta.get('regularMarketPrice')
                        if not latest_price and 'indicators' in chart:
                            # Fallback to last close price
                            closes = chart['indicators']['quote'][0]['close']
                            latest_price = next((c for c in reversed(closes) if c is not None), None)
                        
                        if latest_price:
                            quote = Quote(
                                symbol=symbol,
                                last=float(latest_price),
                                bid=None,  # Not available in chart API
                                ask=None,  # Not available in chart API  
                                ts=datetime.now(timezone.utc),
                                source=self.name
                            )
                            
                            logger.info(f"Yahoo Quote Success: {symbol} @ ${quote.last} from {quote.source}")
                            return quote
                        else:
                            logger.warning(f"Yahoo: No price data for {symbol}")
                            return None
                    else:
                        logger.warning(f"Yahoo: No chart data for {symbol}")
                        return None
                else:
                    error_text = await response.text()
                    logger.error(f"Yahoo quote error {response.status}: {error_text[:200]}")
                    return None
            
        except Exception as e:
            logger.error(f"Yahoo quote error: {e}")
            return None
    
    async def close(self):
        """Close any open connections"""
        pass
