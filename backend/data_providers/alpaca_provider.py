"""
Alpaca Market Data Provider
"""

import aiohttp
import logging
import os
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from ..langgraph.schema import Candle, Quote

logger = logging.getLogger(__name__)

class AlpacaProvider:
    """Alpaca market data provider"""
    
    def __init__(self):
        self.api_key = os.getenv('ALPACA_API_KEY', 'PKXIWT5YXV7AGAJW2JPSSRFLT4')
        self.secret_key = os.getenv('ALPACA_SECRET_KEY', '3NkG3K1tLMZzhnb7rUA9mSfZTrXPGyMwZ93cFxmci1ET')
        self.base_url = "https://data.alpaca.markets/v2"
        
    async def get_candles(self, session: aiohttp.ClientSession, symbol: str, 
                         start: datetime, end: datetime, interval: str = "5m") -> List[Candle]:
        """Get market candles from Alpaca"""
        if not self.api_key or not self.secret_key:
            logger.error("Alpaca API credentials not found")
            return []
            
        try:
            # Map interval to Alpaca format
            timeframe = self._map_interval(interval)
            
            url = f"{self.base_url}/stocks/{symbol}/bars"
            params = {
                'start': start.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'end': end.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'timeframe': timeframe,
                'adjustment': 'raw'
            }
            
            headers = {
                'APCA-API-KEY-ID': self.api_key,
                'APCA-API-SECRET-KEY': self.secret_key
            }
            
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    candles = []
                    for bar in data.get('bars', []):
                        candle = Candle(
                            symbol=symbol,
                            ts=datetime.fromisoformat(bar['t'].replace('Z', '+00:00')),
                            open=float(bar['o']),
                            high=float(bar['h']),
                            low=float(bar['l']),
                            close=float(bar['c']),
                            volume=float(bar['v']),
                            source='alpaca'
                        )
                        candles.append(candle)
                    
                    logger.info(f"Alpaca: Retrieved {len(candles)} candles for {symbol}")
                    return candles
                else:
                    logger.error(f"Alpaca API error: {response.status}")
                    return []
                    
        except Exception as e:
            logger.error(f"Alpaca provider error: {e}")
            return []
    
    async def get_quote(self, session: aiohttp.ClientSession, symbol: str) -> Optional[Quote]:
        """Get latest quote from Alpaca"""
        if not self.api_key or not self.secret_key:
            logger.error("Alpaca API credentials not found")
            return None
            
        try:
            url = f"{self.base_url}/stocks/{symbol}/trades/latest"
            headers = {
                'APCA-API-KEY-ID': self.api_key,
                'APCA-API-SECRET-KEY': self.secret_key
            }
            
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    trade = data.get('trade', {})
                    
                    quote = Quote(
                        symbol=symbol,
                        ts=datetime.fromisoformat(trade['t'].replace('Z', '+00:00')),
                        last=float(trade['p']),
                        bid=None,  # Would need separate quote endpoint
                        ask=None,  # Would need separate quote endpoint
                        source='alpaca'
                    )
                    
                    logger.info(f"Alpaca: Retrieved quote for {symbol}")
                    return quote
                else:
                    logger.error(f"Alpaca quote API error: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"Alpaca quote error: {e}")
            return None
    
    def _map_interval(self, interval: str) -> str:
        """Map standard interval to Alpaca timeframe format"""
        interval_map = {
            '1m': '1Min',
            '5m': '5Min',
            '15m': '15Min',
            '30m': '30Min',
            '1h': '1Hour',
            '1d': '1Day'
        }
        return interval_map.get(interval, '5Min')
