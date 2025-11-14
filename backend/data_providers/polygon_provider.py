"""
Polygon Data Provider - Real-time market data
"""

import aiohttp
import logging
import os
from typing import List, Optional
from datetime import datetime, timezone
from ..langgraph.schema import Candle, Quote
from ..config.settings import Settings

logger = logging.getLogger(__name__)

class PolygonProvider:
    """Polygon.io market data provider"""
    
    def __init__(self):
        self.api_key = os.getenv('POLYGON_API_KEY', 'HjzPIfCoL81x0VCql4Wlfeewe3_US4DA')
        self.base_url = "https://api.polygon.io"
        
    async def get_candles(self, session: aiohttp.ClientSession, symbol: str, start: datetime, end: datetime, 
                         interval: str = "5m") -> List[Candle]:
        """Fetch candles from Polygon"""
        if not self.api_key:
            raise ValueError("Polygon API key not configured")
            
        # Convert interval to Polygon format
        multiplier, timespan = self._parse_interval(interval)
        
        url = f"{self.base_url}/v2/aggs/ticker/{symbol}/range/{multiplier}/{timespan}/{start.strftime('%Y-%m-%d')}/{end.strftime('%Y-%m-%d')}"
        params = {
            "apikey": self.api_key,
            "adjusted": "true",
            "sort": "asc"
        }
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_candles(symbol, data.get("results", []))
                else:
                    logger.error(f"Polygon API error: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Polygon API request failed: {e}")
            return []
    
    async def get_quote(self, session: aiohttp.ClientSession, symbol: str) -> Optional[Quote]:
        """Get real-time quote from Polygon"""
        if not self.api_key:
            return None
            
        url = f"{self.base_url}/v2/last/trade/{symbol}"
        params = {"apikey": self.api_key}
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    result = data.get("results", {})
                    
                    return Quote(
                        symbol=symbol,
                        ts=datetime.fromtimestamp(result.get("t", 0) / 1000, timezone.utc),
                        last=result.get("p", 0),
                        source="polygon"
                    )
        except Exception as e:
            logger.error(f"Polygon quote request failed: {e}")
            
        return None
    
    def _parse_interval(self, interval: str) -> tuple:
        """Parse interval string to Polygon format"""
        if interval == "1m":
            return 1, "minute"
        elif interval == "5m":
            return 5, "minute"
        elif interval == "15m":
            return 15, "minute"
        elif interval == "30m":
            return 30, "minute"
        elif interval == "1h":
            return 1, "hour"
        elif interval == "1d":
            return 1, "day"
        else:
            return 5, "minute"  # Default
    
    def _parse_candles(self, symbol: str, results: List) -> List[Candle]:
        """Parse Polygon candle data"""
        candles = []
        
        for item in results:
            candles.append(Candle(
                symbol=symbol,
                ts=datetime.fromtimestamp(item["t"] / 1000, timezone.utc),
                open=item["o"],
                high=item["h"],
                low=item["l"],
                close=item["c"],
                volume=item["v"],
                source="polygon"
            ))
        
        return candles
