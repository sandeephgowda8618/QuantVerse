"""
Market Data Router - Unified API access with fallback logic
Implements primary/fallback pattern for all market data providers
"""

import logging
import asyncio
import aiohttp
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import time
from ..langgraph.schema import Candle, Quote

logger = logging.getLogger(__name__)

class MarketDataRouter:
    """
    Unified market data access with intelligent routing:
    Primary: Polygon → Fallback: Alpaca → Emergency: Yahoo
    """
    
    def __init__(self):
        self.session = None
        self.providers = {}
        self._initialize_providers()

    def _initialize_providers(self):
        """Initialize all available providers"""
        try:
            from .polygon_provider import PolygonProvider
            from .alpaca_provider import AlpacaProvider  
            from .yahoo_provider import YahooProvider
            from .tiingo_provider import TiingoProvider
            from .twelvedata_provider import TwelveDataProvider
            from .finnhub_provider import FinnhubProvider
            
            # Prioritize working APIs first
            self.providers = {
                'tiingo': TiingoProvider(),
                'twelvedata': TwelveDataProvider(), 
                'finnhub': FinnhubProvider(),
                'yahoo': YahooProvider(),
                'alpaca': AlpacaProvider(),
                'polygon': PolygonProvider()
            }
            
            logger.info(f"Initialized {len(self.providers)} market data providers")
            
        except ImportError as e:
            logger.warning(f"Some providers not available: {e}")
            # Use mock provider for testing
            from .mock_provider import MockMarketProvider
            self.providers = {'mock': MockMarketProvider()}

    async def __aenter__(self):
        """Async context manager entry"""
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session and not self.session.closed:
            await self.session.close()

    async def get_candles(self, 
                         symbol: str, 
                         start: datetime, 
                         end: datetime, 
                         interval: str = '5m',
                         max_retries: int = 2) -> List[Candle]:
        """
        Get candlestick data with fallback logic and retry mechanism
        """
        provider_order = ['tiingo', 'twelvedata', 'finnhub', 'yahoo', 'alpaca', 'polygon', 'mock']
        
        for provider_name in provider_order:
            if provider_name not in self.providers:
                continue
                
            for retry in range(max_retries + 1):
                try:
                    provider = self.providers[provider_name]
                    if not self.session:
                        self.session = aiohttp.ClientSession()
                        
                    candles = await provider.get_candles(
                        self.session, symbol, start, end, interval
                    )
                    
                    if candles and len(candles) > 0:
                        logger.info(f"Got {len(candles)} candles from {provider_name} (attempt {retry + 1})")
                        return candles
                        
                except Exception as e:
                    error_msg = f"Provider {provider_name} failed (attempt {retry + 1}/{max_retries + 1}): {e}"
                    if retry < max_retries:
                        logger.warning(error_msg + " - retrying...")
                        await asyncio.sleep(1 * (retry + 1))  # Exponential backoff
                    else:
                        logger.error(error_msg + " - giving up on this provider")
                    continue
                
                # If we get here, this attempt failed
                break
        
        logger.warning(f"All providers failed for {symbol} candles")
        return []

    async def get_quote(self, symbol: str, max_retries: int = 2) -> Optional[Quote]:
        """
        Get latest quote with fallback logic and retry mechanism
        """
        provider_order = ['tiingo', 'twelvedata', 'finnhub', 'alpaca', 'yahoo', 'polygon', 'mock']
        
        for provider_name in provider_order:
            if provider_name not in self.providers:
                continue
                
            for retry in range(max_retries + 1):
                try:
                    provider = self.providers[provider_name]
                    if not self.session:
                        self.session = aiohttp.ClientSession()
                        
                    quote = await provider.get_quote(self.session, symbol)
                    
                    if quote:
                        logger.info(f"Got quote for {symbol} from {provider_name} (attempt {retry + 1})")
                        return quote
                        
                except Exception as e:
                    error_msg = f"Provider {provider_name} failed for quote (attempt {retry + 1}/{max_retries + 1}): {e}"
                    if retry < max_retries:
                        logger.warning(error_msg + " - retrying...")
                        await asyncio.sleep(0.5 * (retry + 1))  # Quick retry for quotes
                    else:
                        logger.error(error_msg + " - giving up on this provider")
                    continue
                
                # If we get here, this attempt failed
                break
        
        logger.warning(f"All providers failed for {symbol} quote")
        return None

    async def get_options_chain(self, symbol: str, expiration: Optional[str] = None) -> List[Dict]:
        """
        Get options chain data
        """
        provider_order = ['polygon', 'alpaca', 'mock']
        
        for provider_name in provider_order:
            if provider_name not in self.providers:
                continue
                
            try:
                provider = self.providers[provider_name]
                if hasattr(provider, 'get_options_chain'):
                    if not self.session:
                        self.session = aiohttp.ClientSession()
                        
                    options = await provider.get_options_chain(
                        self.session, symbol, expiration
                    )
                    
                    if options:
                        logger.info(f"Got options chain for {symbol} from {provider_name}")
                        return options
                        
            except Exception as e:
                logger.error(f"Provider {provider_name} failed for options: {e}")
                continue
        
        logger.warning(f"All providers failed for {symbol} options")
        return []
