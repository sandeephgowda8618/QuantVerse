"""
TwelveData Market Data Provider
Real-time and historical market data with 800 requests/day limit
"""

import logging
import asyncio
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
import aiohttp
import os

from .interfaces import MarketDataProvider, Quote, Candle

logger = logging.getLogger(__name__)


class TwelveDataProvider(MarketDataProvider):
    """TwelveData API provider for market data"""
    
    def __init__(self):
        self.name = "twelvedata"
        self.base_url = "https://api.twelvedata.com"
        self.api_key = os.getenv('TWELVEDATA_API_KEY')
        
        if not self.api_key:
            raise ValueError("TWELVEDATA_API_KEY environment variable required")
            
        logger.info(f"TwelveData provider initialized with key: {self.api_key[:10]}...")
    
    async def get_latest_quote(self, session, symbol: str) -> Optional[Quote]:
        """Interface method - delegate to get_quote"""
        return await self.get_quote(session, symbol)
    
    async def get_intraday_candles(self, session, symbol: str, start: datetime, 
                                  end: datetime, interval: str) -> List[Candle]:
        """Interface method - delegate to get_candles"""
        return await self.get_candles(session, symbol, start, end, interval)
    
    async def get_quote(self, session, symbol: str) -> Optional[Quote]:
        """Get real-time quote"""
        try:
            url = f"{self.base_url}/quote"
            params = {
                'symbol': symbol,
                'apikey': self.api_key
            }
            
            # Log API call
            logger.info(f"TwelveData Quote API Call: {url}")
            api_key_masked = f"{self.api_key[:8]}..." if self.api_key else "None"
            logger.info(f"TwelveData Quote Params: symbol={symbol}, apikey={api_key_masked}")
            
            async with session.get(url, params=params) as response:
                # Log response status
                logger.info(f"TwelveData Quote Response: Status {response.status}")
                
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"TwelveData quote error {response.status}: {error_text}")
                    return None
                
                data = await response.json()
                
                # Log raw response data (truncated)
                data_str = str(data)[:200] + "..." if len(str(data)) > 200 else str(data)
                logger.info(f"TwelveData Quote Raw Response: {data_str}")
                
                # Check for API error
                if 'code' in data and data['code'] != 200:
                    logger.error(f"TwelveData API error: {data.get('message', 'Unknown error')}")
                    return None
                
                quote = Quote(
                    symbol=symbol,
                    last=float(data['close']),
                    bid=float(data.get('high', data['close'])),
                    ask=float(data.get('low', data['close'])),
                    ts=datetime.now(timezone.utc),
                    source=self.name
                )
                
                # Log processed quote
                logger.info(f"TwelveData Quote Success: {symbol} @ ${quote.last} from {quote.source}")
                return quote
                    
        except Exception as e:
            logger.error(f"TwelveData quote error for {symbol}: {e}")
            return None
    
    async def get_candles(self, session, symbol: str, start: datetime, end: datetime, 
                         timeframe: str = '5m') -> List[Candle]:
        """Get historical candles"""
        try:
            # Convert timeframe
            interval_map = {
                '1m': '1min', '5m': '5min', '15m': '15min', 
                '30m': '30min', '1h': '1h', '1d': '1day'
            }
            interval = interval_map.get(timeframe, '5min')
            
            url = f"{self.base_url}/time_series"
            params = {
                'symbol': symbol,
                'interval': interval,
                'outputsize': 5000,  # Max data points
                'apikey': self.api_key
            }
            
            # Log API call details
            logger.info(f"TwelveData Candles API Call: {url}")
            api_key_masked = f"{self.api_key[:8]}..." if self.api_key else "None"
            logger.info(f"TwelveData Candles Params: symbol={symbol}, interval={interval}, outputsize=5000, apikey={api_key_masked}")
            logger.info(f"TwelveData Candles Time Range: {start.strftime('%Y-%m-%d %H:%M:%S')} to {end.strftime('%Y-%m-%d %H:%M:%S')}")
            
            async with session.get(url, params=params) as response:
                # Log response status
                logger.info(f"TwelveData Candles Response: Status {response.status}")
                
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"TwelveData candles error {response.status}: {error_text}")
                    return []
                
                data = await response.json()
                
                # Log raw response structure
                logger.info(f"TwelveData Candles Response Keys: {list(data.keys())}")
                if 'values' in data:
                    values_count = len(data.get('values', []))
                    logger.info(f"TwelveData Candles Raw Values Count: {values_count}")
                
                # Check for API error
                if 'code' in data and data['code'] != 200:
                    logger.error(f"TwelveData API error: {data.get('message', 'Unknown error')}")
                    return []
                
                values = data.get('values', [])
                if not values:
                    logger.warning(f"No candle data returned for {symbol}")
                    return []
                
                candles = []
                processed_count = 0
                filtered_count = 0
                
                for item in values:
                    try:
                        # Parse datetime - TwelveData format: "2025-11-14 12:10:00" (Eastern time)
                        dt_str = item['datetime']
                        # Parse as Eastern time and convert to UTC
                        from zoneinfo import ZoneInfo
                        eastern = ZoneInfo('America/New_York')
                        ts = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S').replace(tzinfo=eastern)
                        ts = ts.astimezone(timezone.utc)
                        
                        candle = Candle(
                            symbol=symbol,
                            ts=ts,
                            open=float(item['open']),
                            high=float(item['high']),
                            low=float(item['low']),
                            close=float(item['close']),
                            volume=float(item['volume']),
                            source=self.name
                        )
                        candles.append(candle)
                        processed_count += 1
                        
                    except (KeyError, ValueError) as e:
                        logger.warning(f"Invalid candle data: {item}, error: {e}")
                        continue
                
                # Sort by timestamp (oldest first)
                candles.sort(key=lambda x: x.ts)
                
                # Filter by time range
                filtered_candles = [c for c in candles if start <= c.ts <= end]
                filtered_count = len(filtered_candles)
                
                # Log processing results
                logger.info(f"TwelveData Candles Processing: {processed_count} parsed, {filtered_count} in time range")
                if filtered_candles:
                    first_candle = filtered_candles[0]
                    last_candle = filtered_candles[-1]
                    logger.info(f"TwelveData Candles Range: ${first_candle.close} @ {first_candle.ts.strftime('%H:%M')} to ${last_candle.close} @ {last_candle.ts.strftime('%H:%M')}")
                
                logger.info(f"TwelveData Candles Success: Retrieved {filtered_count} candles for {symbol}")
                return filtered_candles
                
        except Exception as e:
            logger.error(f"TwelveData candles error for {symbol}: {e}")
            return []
    
    async def get_news(self, symbol: str, limit: int = 10) -> List[Dict[str, Any]]:
        """TwelveData doesn't provide news, return empty list"""
        return []
    
    async def close(self):
        """Close any open connections"""
        pass