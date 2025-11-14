"""
Market Data Agent - Real-time market analysis using multiple data providers
Fetches candles, volume, VWAP, orderbook data from Polygon, Alpaca, Tiingo APIs
"""

import logging
import asyncio
import aiohttp
import yfinance as yf
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, timezone
from dataclasses import asdict
import numpy as np

from ..langgraph.schema import AgentOutput
from ..data_providers.market_router import MarketDataRouter
from ..config.settings import Settings

logger = logging.getLogger(__name__)

class MarketDataAgent:
    """
    Market Data Agent - Fetches and analyzes real-time market data
    """
    
    def __init__(self):
        self.settings = Settings()
        self.market_router = MarketDataRouter()
        
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Main execution method for market data analysis
        """
        try:
            logger.info(f"MarketAgent analyzing {symbol} for query: {query}")
            
            # Set default time window
            if not end_time:
                end_time = datetime.now(timezone.utc)
            if not start_time:
                start_time = end_time - timedelta(days=1)  # Default: last 24 hours
            
            # Fetch market data
            market_data = await self._fetch_market_data(symbol, start_time, end_time)
            
            # Compute technical indicators
            indicators = self._compute_indicators(market_data)
            
            # Analyze price movement
            analysis = self._analyze_movement(market_data, indicators, query)
            
            # Build response
            return AgentOutput(
                agent_name="market",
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
            logger.error(f"MarketAgent failed for {symbol}: {e}")
            return AgentOutput(
                agent_name="market",
                confidence=0.1,
                key_finding=f"Market data analysis failed: {str(e)}",
                metrics=[],
                evidence=[]
            )
    
    async def _fetch_market_data(self, symbol: str, start_time: datetime, 
                                end_time: datetime) -> Dict[str, Any]:
        """
        Fetch comprehensive market data from multiple sources
        """
        market_data = {
            "candles": [],
            "current_price": None,
            "volume_profile": {},
            "orderbook": None
        }
        
        try:
            # Primary: Get candles from market router (Polygon/Alpaca fallback)
            async with self.market_router as router:
                candles = await router.get_candles(
                    symbol, start_time, end_time, "5m"
                )
                market_data["candles"] = [asdict(c) for c in candles] if candles else []
                
                # Get current quote
                quote = await router.get_quote(symbol)
                if quote:
                    market_data["current_price"] = quote.last
            
            # Fallback: Use yfinance for additional data
            if not market_data["candles"]:
                market_data["candles"] = await self._fetch_yfinance_data(symbol, start_time, end_time)
            
        except Exception as e:
            logger.error(f"Error fetching market data for {symbol}: {e}")
            # Fallback to yfinance
            market_data["candles"] = await self._fetch_yfinance_data(symbol, start_time, end_time)
        
        return market_data
    
    async def _fetch_yfinance_data(self, symbol: str, start_time: datetime, 
                                  end_time: datetime) -> List[Dict]:
        """
        Fallback data fetch using yfinance
        """
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(
                start=start_time.date(),
                end=end_time.date(),
                interval="5m"
            )
            
            candles = []
            for timestamp, row in hist.iterrows():
                # Handle pandas timestamp conversion
                try:
                    ts = timestamp.to_pydatetime()
                except AttributeError:
                    ts = timestamp if isinstance(timestamp, datetime) else datetime.now(timezone.utc)
                    
                candles.append({
                    "symbol": symbol,
                    "ts": ts,
                    "open": float(row["Open"]),
                    "high": float(row["High"]),
                    "low": float(row["Low"]),
                    "close": float(row["Close"]),
                    "volume": int(row["Volume"]),
                    "source": "yfinance"
                })
            
            logger.info(f"Fetched {len(candles)} candles via yfinance for {symbol}")
            return candles
            
        except Exception as e:
            logger.error(f"YFinance fallback failed for {symbol}: {e}")
            return []
    
    def _compute_indicators(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compute technical indicators from price data
        """
        candles = market_data["candles"]
        if not candles:
            return {"vwap": None, "volume_spike": 0, "price_change": 0}
        
        # Extract price and volume arrays
        prices = [c.get("close", 0) for c in candles]
        volumes = [c.get("volume", 0) for c in candles]
        highs = [c.get("high", 0) for c in candles]
        lows = [c.get("low", 0) for c in candles]
        
        if len(prices) < 2:
            return {"vwap": None, "volume_spike": 0, "price_change": 0}
        
        # VWAP calculation
        typical_prices = [(h + l + c) / 3 for h, l, c in zip(highs, lows, prices)]
        vwap = sum(tp * v for tp, v in zip(typical_prices, volumes)) / sum(volumes) if sum(volumes) > 0 else prices[-1]
        
        # Volume analysis
        avg_volume = np.mean(volumes) if volumes else 0
        latest_volume = volumes[-1] if volumes else 0
        volume_spike = latest_volume / avg_volume if avg_volume > 0 else 1
        
        # Price movement
        price_change = (prices[-1] - prices[0]) / prices[0] * 100 if prices[0] != 0 else 0
        
        # VWAP deviation
        vwap_deviation = (prices[-1] - vwap) / vwap * 100 if vwap != 0 else 0
        
        return {
            "vwap": vwap,
            "vwap_deviation": vwap_deviation,
            "volume_spike": volume_spike,
            "price_change": price_change,
            "avg_volume": avg_volume,
            "latest_volume": latest_volume
        }
    
    def _analyze_movement(self, market_data: Dict[str, Any], indicators: Dict[str, Any], 
                         query: str) -> Dict[str, Any]:
        """
        Analyze price movement and generate insights
        """
        candles = market_data["candles"]
        
        if not candles:
            return {
                "confidence": 0.1,
                "summary": "Insufficient market data available",
                "metrics": [],
                "evidence": []
            }
        
        # Analyze movement characteristics
        price_change = indicators.get("price_change", 0)
        volume_spike = indicators.get("volume_spike", 1)
        vwap_deviation = indicators.get("vwap_deviation", 0)
        
        # Generate summary based on analysis
        movement_type = "neutral"
        if abs(price_change) > 2:
            movement_type = "strong drop" if price_change < 0 else "strong rally"
        elif abs(price_change) > 0.5:
            movement_type = "moderate decline" if price_change < 0 else "moderate gain"
        
        # Confidence based on data quality and signal strength
        confidence = min(0.9, 0.3 + 
                        (len(candles) / 100) * 0.3 + 
                        (min(abs(price_change), 5) / 5) * 0.3)
        
        # Generate summary
        summary = self._generate_summary(movement_type, price_change, volume_spike, vwap_deviation)
        
        # Prepare metrics for visualization
        metrics = [
            {
                "name": "price_series",
                "type": "timeseries",
                "points": [
                    {
                        "t": c.get("ts", datetime.now()).isoformat() if isinstance(c.get("ts"), datetime) else str(c.get("ts", "")),
                        "o": c.get("open", 0),
                        "h": c.get("high", 0), 
                        "l": c.get("low", 0),
                        "c": c.get("close", 0),
                        "v": c.get("volume", 0)
                    } for c in candles[-50:]  # Last 50 points for performance
                ]
            },
            {
                "name": "price_change_percent",
                "type": "scalar",
                "value": round(price_change, 2),
                "unit": "percent"
            },
            {
                "name": "volume_spike_factor",
                "type": "scalar", 
                "value": round(volume_spike, 2),
                "unit": "x"
            },
            {
                "name": "vwap_deviation",
                "type": "scalar",
                "value": round(vwap_deviation, 2),
                "unit": "percent"
            }
        ]
        
        # Evidence
        evidence = [
            {
                "type": "market_data",
                "source": "market_data_router",
                "timestamp": candles[-1].get("ts", datetime.now()).isoformat() if isinstance(candles[-1].get("ts"), datetime) else str(candles[-1].get("ts", "")),
                "description": f"Current price: ${candles[-1].get('close', 0):.2f}, Volume: {candles[-1].get('volume', 0):,}"
            }
        ]
        
        return {
            "confidence": confidence,
            "summary": summary,
            "metrics": metrics,
            "evidence": evidence
        }
    
    def _generate_summary(self, movement_type: str, price_change: float, 
                         volume_spike: float, vwap_deviation: float) -> str:
        """
        Generate human-readable summary of market analysis
        """
        volume_desc = ""
        if volume_spike > 2:
            volume_desc = f" with {volume_spike:.1f}x above-average volume"
        elif volume_spike < 0.5:
            volume_desc = " on low volume"
        
        vwap_desc = ""
        if abs(vwap_deviation) > 1:
            direction = "above" if vwap_deviation > 0 else "below"
            vwap_desc = f", trading {abs(vwap_deviation):.1f}% {direction} VWAP"
        
        return (f"Stock shows {movement_type} of {price_change:+.2f}%"
               f"{volume_desc}{vwap_desc}.")
    
    def _compute_indicators(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compute technical indicators from price data
        """
        candles = market_data["candles"]
        if not candles:
            return {"vwap": None, "volume_spike": 0, "price_change": 0}
        
        # Extract price and volume arrays
        prices = [c["close"] for c in candles]
        volumes = [c["volume"] for c in candles]
        highs = [c["high"] for c in candles]
        lows = [c["low"] for c in candles]
        
        if len(prices) < 2:
            return {"vwap": None, "volume_spike": 0, "price_change": 0}
        
        # VWAP calculation
        typical_prices = [(h + l + c) / 3 for h, l, c in zip(highs, lows, prices)]
        vwap = sum(tp * v for tp, v in zip(typical_prices, volumes)) / sum(volumes) if sum(volumes) > 0 else prices[-1]
        
        # Volume analysis
        avg_volume = np.mean(volumes) if volumes else 0
        latest_volume = volumes[-1] if volumes else 0
        volume_spike = latest_volume / avg_volume if avg_volume > 0 else 1
        
        # Price movement
        price_change = (prices[-1] - prices[0]) / prices[0] * 100 if prices[0] != 0 else 0
        
        # VWAP deviation
        vwap_deviation = (prices[-1] - vwap) / vwap * 100 if vwap != 0 else 0
        
        return {
            "vwap": vwap,
            "vwap_deviation": vwap_deviation,
            "volume_spike": volume_spike,
            "price_change": price_change,
            "avg_volume": avg_volume,
            "latest_volume": latest_volume
        }
    
    def _analyze_movement(self, market_data: Dict[str, Any], indicators: Dict[str, Any], 
                         query: str) -> Dict[str, Any]:
        """
        Analyze price movement and generate insights
        """
        candles = market_data["candles"]
        
        if not candles:
            return {
                "confidence": 0.1,
                "summary": "Insufficient market data available",
                "metrics": [],
                "evidence": []
            }
        
        # Analyze movement characteristics
        price_change = indicators.get("price_change", 0)
        volume_spike = indicators.get("volume_spike", 1)
        vwap_deviation = indicators.get("vwap_deviation", 0)
        
        # Generate summary based on analysis
        movement_type = "neutral"
        if abs(price_change) > 2:
            movement_type = "strong drop" if price_change < 0 else "strong rally"
        elif abs(price_change) > 0.5:
            movement_type = "moderate decline" if price_change < 0 else "moderate gain"
        
        # Confidence based on data quality and signal strength
        confidence = min(0.9, 0.3 + 
                        (len(candles) / 100) * 0.3 + 
                        (min(abs(price_change), 5) / 5) * 0.3)
        
        # Generate summary
        summary = self._generate_summary(movement_type, price_change, volume_spike, vwap_deviation)
        
        # Prepare metrics for visualization
        metrics = [
            {
                "name": "price_series",
                "type": "timeseries",
                "points": [
                    {
                        "t": c["timestamp"],
                        "o": c["open"],
                        "h": c["high"], 
                        "l": c["low"],
                        "c": c["close"],
                        "v": c["volume"]
                    } for c in candles[-50:]  # Last 50 points for performance
                ]
            },
            {
                "name": "price_change_percent",
                "type": "scalar",
                "value": round(price_change, 2),
                "unit": "percent"
            },
            {
                "name": "volume_spike_factor",
                "type": "scalar", 
                "value": round(volume_spike, 2),
                "unit": "x"
            },
            {
                "name": "vwap_deviation",
                "type": "scalar",
                "value": round(vwap_deviation, 2),
                "unit": "percent"
            }
        ]
        
        # Evidence
        evidence = [
            {
                "type": "market_data",
                "source": "market_data_router",
                "timestamp": candles[-1]["timestamp"],
                "description": f"Current price: ${candles[-1]['close']:.2f}, Volume: {candles[-1]['volume']:,}"
            }
        ]
        
        return {
            "confidence": confidence,
            "summary": summary,
            "metrics": metrics,
            "evidence": evidence
        }
    
    def _generate_summary(self, movement_type: str, price_change: float, 
                         volume_spike: float, vwap_deviation: float) -> str:
        """
        Generate human-readable summary of market analysis
        """
        volume_desc = ""
        if volume_spike > 2:
            volume_desc = f" with {volume_spike:.1f}x above-average volume"
        elif volume_spike < 0.5:
            volume_desc = " on low volume"
        
        vwap_desc = ""
        if abs(vwap_deviation) > 1:
            direction = "above" if vwap_deviation > 0 else "below"
            vwap_desc = f", trading {abs(vwap_deviation):.1f}% {direction} VWAP"
        
        return (f"Stock shows {movement_type} of {price_change:+.2f}%"
               f"{volume_desc}{vwap_desc}.")
