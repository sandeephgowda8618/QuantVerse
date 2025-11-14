"""
Mock Market Data Provider for testing and fallback
"""

import aiohttp
from typing import List, Optional, Dict
from datetime import datetime, timedelta, timezone
import random
from ..langgraph.schema import Candle, Quote

class MockMarketProvider:
    """Mock market data provider for testing"""
    
    def __init__(self):
        self.name = "mock"
    
    async def get_candles(self, session: aiohttp.ClientSession, symbol: str, start: datetime, end: datetime, 
                         interval: str = "5m") -> List[Candle]:
        """Generate mock candle data"""
        candles = []
        
        # Parse interval for step size
        interval_minutes = self._parse_interval(interval)
        
        current_time = start
        base_price = 100 + random.uniform(-20, 20)  # Random base price
        
        while current_time < end:
            # Generate realistic price movement
            price_change = random.uniform(-0.02, 0.02)  # +/- 2%
            
            open_price = base_price
            close_price = base_price * (1 + price_change)
            high_price = max(open_price, close_price) * (1 + random.uniform(0, 0.01))
            low_price = min(open_price, close_price) * (1 - random.uniform(0, 0.01))
            volume = random.randint(50000, 500000)
            
            candles.append(Candle(
                symbol=symbol,
                ts=current_time,
                open=round(open_price, 2),
                high=round(high_price, 2),
                low=round(low_price, 2),
                close=round(close_price, 2),
                volume=volume,
                source="mock"
            ))
            
            base_price = close_price
            current_time += timedelta(minutes=interval_minutes)
            
        return candles
    
    async def get_quote(self, session: aiohttp.ClientSession, symbol: str) -> Optional[Quote]:
        """Generate mock quote data"""
        price = 100 + random.uniform(-20, 20)
        spread = random.uniform(0.01, 0.05)
        
        return Quote(
            symbol=symbol,
            ts=datetime.now(timezone.utc),
            last=round(price, 2),
            bid=round(price - spread/2, 2),
            ask=round(price + spread/2, 2),
            source="mock"
        )
    
    def _parse_interval(self, interval: str) -> int:
        """Convert interval to minutes"""
        if interval == "1m":
            return 1
        elif interval == "5m":
            return 5
        elif interval == "15m":
            return 15
        elif interval == "30m":
            return 30
        elif interval == "1h":
            return 60
        elif interval == "1d":
            return 1440
        else:
            return 5  # Default to 5 minutes
    
    async def get_options_chain(self, session: aiohttp.ClientSession, symbol: str, expiration: Optional[str] = None) -> List[Dict]:
        """Generate mock options chain data"""
        import random
        
        # Generate mock options chain
        options = []
        base_price = 100 + random.uniform(-20, 20)
        
        # Generate a few strike prices around current price
        strikes = [base_price + (i * 5) for i in range(-5, 6)]
        
        for strike in strikes:
            # Mock call option
            call_option = {
                'symbol': f"{symbol}_CALL_{strike}",
                'strike': strike,
                'type': 'call',
                'bid': max(0, base_price - strike - random.uniform(0, 2)),
                'ask': max(0, base_price - strike + random.uniform(0, 2)),
                'volume': random.randint(0, 1000),
                'open_interest': random.randint(100, 5000)
            }
            
            # Mock put option  
            put_option = {
                'symbol': f"{symbol}_PUT_{strike}",
                'strike': strike,
                'type': 'put',
                'bid': max(0, strike - base_price - random.uniform(0, 2)),
                'ask': max(0, strike - base_price + random.uniform(0, 2)),
                'volume': random.randint(0, 1000),
                'open_interest': random.randint(100, 5000)
            }
            
            options.extend([call_option, put_option])
        
        return options
