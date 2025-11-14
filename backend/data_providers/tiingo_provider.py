"""
Tiingo Provider - High-quality OHLCV data
Based on working curl examples from .env.backup
"""

import aiohttp
import logging
import os
import time
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from ..langgraph.schema import Candle, Quote
from ..utils.api_logger import api_logger

logger = logging.getLogger(__name__)

class TiingoProvider:
    """Tiingo provider for high-quality market data - EXACTLY as per working .env.backup examples"""
    
    def __init__(self):
        # Use the working API key from .env.backup
        self.api_key = os.getenv('TIINGO_API_KEY', '6a7a300f9ef41952c37900ec55e5fbee8690c8be')
        self.daily_url = "https://api.tiingo.com/tiingo/daily"
        self.iex_url = "https://api.tiingo.com/iex"
        
    async def get_candles(self, session: aiohttp.ClientSession, symbol: str, 
                         start: datetime, end: datetime, interval: str = '5m') -> List[Candle]:
        """
        Get candle data from Tiingo - Based on working curl example:
        curl -s "https://api.tiingo.com/tiingo/daily/GOOG/prices" -H "Authorization: Token 6a7a..."
        """
        if not self.api_key:
            logger.error("Tiingo API key not found")
            return []
            
        start_time = time.time()
        
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Token {self.api_key}"
            }
            
            # Use daily endpoint for reliable data (as per your working example)
            url = f"{self.daily_url}/{symbol}/prices"
            params = {
                'startDate': start.strftime('%Y-%m-%d'),
                'endDate': end.strftime('%Y-%m-%d')
            }
            
            async with session.get(url, headers=headers, params=params) as response:
                duration_ms = (time.time() - start_time) * 1000
                
                if response.status == 200:
                    data = await response.json()
                    
                    # Log successful API call
                    api_logger.log_api_call(
                        provider="tiingo",
                        endpoint=url,
                        method="GET",
                        params=params,
                        headers=headers,
                        response_status=response.status,
                        response_data=data,
                        duration_ms=duration_ms
                    )
                    
                    candles = []
                    for item in data:
                        # Use the exact field names from your working response
                        candle = Candle(
                            symbol=symbol,
                            ts=datetime.fromisoformat(item['date'].replace('Z', '+00:00')),
                            open=float(item['open']),
                            high=float(item['high']),
                            low=float(item['low']),
                            close=float(item['close']),
                            volume=int(item['volume']),
                            source='tiingo'
                        )
                        candles.append(candle)
                    
                    logger.info(f"Tiingo: Retrieved {len(candles)} daily candles for {symbol}")
                    return candles
                else:
                    error_text = await response.text()
                    
                    # Log failed API call
                    api_logger.log_api_call(
                        provider="tiingo",
                        endpoint=url,
                        method="GET",
                        params=params,
                        headers=headers,
                        response_status=response.status,
                        error=f"HTTP {response.status}: {error_text}",
                        duration_ms=duration_ms
                    )
                    
                    logger.error(f"Tiingo API error: {response.status}")
                    return []
                    
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            
            # Log exception
            api_logger.log_api_call(
                provider="tiingo",
                endpoint=f"{self.daily_url}/{symbol}/prices",
                method="GET",
                params=params,
                headers=headers,
                error=str(e),
                duration_ms=duration_ms
            )
            
            logger.error(f"Tiingo provider error: {e}")
            return []
    
    async def get_quote(self, session: aiohttp.ClientSession, symbol: str) -> Optional[Quote]:
        """
        Get latest quote from Tiingo - Based on working curl example:
        curl -s "https://api.tiingo.com/iex/GOOG" -H "Authorization: Token 6a7a..."
        Response: [{"ticker":"GOOG","tngoLast":286.345,"prevClose":291.74,...}]
        """
        if not self.api_key:
            logger.error("Tiingo API key not found")
            return None
            
        try:
            headers = {
                "Content-Type": "application/json", 
                "Authorization": f"Token {self.api_key}"
            }
            
            # Use IEX endpoint for real-time data (as per your working example)
            url = f"{self.iex_url}/{symbol}"
            
            # Log API call details
            logger.info(f"Tiingo Quote API Call: {url}")
            api_key_masked = f"{self.api_key[:8]}..." if self.api_key else "None"
            logger.info(f"Tiingo Quote Params: symbol={symbol}, apikey={api_key_masked}")
            
            async with session.get(url, headers=headers) as response:
                # Log response status
                logger.info(f"Tiingo Quote Response: Status {response.status}")
                
                if response.status == 200:
                    data = await response.json()
                    
                    # Log raw response
                    logger.info(f"Tiingo Quote Raw Response: {data}")
                    
                    if data and len(data) > 0:
                        item = data[0]  # First item in array response
                        quote = Quote(
                            symbol=symbol,
                            ts=datetime.fromisoformat(item['timestamp'].replace('Z', '+00:00')),
                            last=float(item['tngoLast']),  # Use tngoLast as per your example
                            bid=None,  # Not provided by Tiingo IEX
                            ask=None,  # Not provided by Tiingo IEX
                            high=float(item.get('high', 0)) if item.get('high') else None,  # Daily high
                            low=float(item.get('low', 0)) if item.get('low') else None,   # Daily low
                            source='tiingo'
                        )
                        
                        # Log successful quote with high/low
                        high_low_info = f" (High: ${quote.high}, Low: ${quote.low})" if quote.high and quote.low else ""
                        logger.info(f"Tiingo Quote Success: {symbol} @ ${quote.last}{high_low_info} from {quote.source} at {quote.ts}")
                        return quote
                else:
                    logger.error(f"Tiingo quote API error: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Tiingo quote error: {e}")
            return None
