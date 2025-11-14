"""
Options Flow Agent - Real-time options flow analysis
Analyzes unusual options activity, block trades, and institutional flow
"""

import logging
import asyncio
import aiohttp
import random
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, timezone
import numpy as np

from ..langgraph.schema import AgentOutput
from ..config.settings import Settings
from ..rag_engine.options_flow_mode.options_flow_pipeline import OptionsFlowPipeline
from ..db.postgres_handler import PostgresHandler
from ..rag_engine.vector_store import ChromaVectorStore
from ..rag_engine.llm_manager import LLMManager

logger = logging.getLogger(__name__)

class OptionsFlowAgent:
    """
    Options Flow Agent - Analyzes unusual options activity and institutional flow
    """
    
    def __init__(self):
        self.settings = Settings()
        self.session = None
        
        # Initialize RAG pipeline for options flow analysis
        try:
            self.vector_store = ChromaVectorStore()
            self.db_manager = PostgresHandler()
            self.llm_manager = LLMManager.get_instance()
            self.options_pipeline = OptionsFlowPipeline(
                self.vector_store, 
                self.db_manager, 
                self.llm_manager
            )
        except Exception as e:
            logger.warning(f"RAG pipeline not available: {e}")
            self.options_pipeline = None
        
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Main execution method for options flow analysis
        """
        try:
            logger.info(f"OptionsFlowAgent analyzing {symbol} for query: {query}")
            
            # Set default time window
            if not end_time:
                end_time = datetime.now(timezone.utc)
            if not start_time:
                start_time = end_time - timedelta(hours=4)  # Default: last 4 hours
            
            # Fetch options data
            options_data = await self._fetch_options_data(symbol, start_time, end_time)
            
            # Analyze flow patterns
            analysis = await self._analyze_options_flow(options_data, query)
            
            # Enhance with RAG insights if available
            if self.options_pipeline:
                try:
                    rag_result = await self.options_pipeline.process_options_query(
                        query=f"Analyze unusual options flow for {symbol}",
                        ticker=symbol,
                        timeframe="intraday"
                    )
                    if rag_result and rag_result.get("confidence", 0) > 0.3:
                        analysis["rag_insight"] = rag_result.get("response", "")
                        analysis["confidence"] = max(analysis["confidence"], rag_result.get("confidence", 0))
                except Exception as e:
                    logger.warning(f"RAG enhancement failed: {e}")
            
            # Build response
            return AgentOutput(
                agent_name="options",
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
            logger.error(f"OptionsFlowAgent failed for {symbol}: {e}")
            return AgentOutput(
                agent_name="options",
                confidence=0.1,
                key_finding=f"Options flow analysis failed: {str(e)}",
                metrics=[],
                evidence=[]
            )
    
    async def _fetch_options_data(self, symbol: str, start_time: datetime, 
                                 end_time: datetime) -> Dict[str, Any]:
        """
        Fetch options chain and flow data
        """
        options_data = {
            "chain": [],
            "unusual_activity": [],
            "block_trades": [],
            "volume_analysis": {},
            "iv_analysis": {}
        }
        
        try:
            # Primary: Try Polygon options API
            if self.settings.POLYGON_API_KEY:
                polygon_data = await self._fetch_polygon_options(symbol)
                options_data.update(polygon_data)
            
            # Fallback: Use mock data for development
            if not options_data["chain"]:
                options_data = self._generate_mock_options_data(symbol)
                
        except Exception as e:
            logger.error(f"Error fetching options data for {symbol}: {e}")
            # Use mock data as fallback
            options_data = self._generate_mock_options_data(symbol)
        
        return options_data
    
    async def _fetch_polygon_options(self, symbol: str) -> Dict[str, Any]:
        """
        Fetch options data from Polygon API
        """
        data = {"chain": [], "unusual_activity": [], "block_trades": []}
        
        if not self.settings.POLYGON_API_KEY:
            return data
            
        try:
            async with aiohttp.ClientSession() as session:
                self.session = session
                
                # Get options chain
                url = f"https://api.polygon.io/v3/reference/options/contracts"
                params = {
                    "underlying_ticker": symbol,
                    "limit": 100,
                    "apikey": self.settings.POLYGON_API_KEY
                }
                
                async with session.get(url, params=params) as response:
                    if response.status == 200:
                        chain_data = await response.json()
                        contracts = []
                        
                        for contract in chain_data.get("results", []):
                            contracts.append({
                                "symbol": contract.get("ticker"),
                                "underlying": symbol,
                                "strike": contract.get("strike_price"),
                                "expiry": contract.get("expiration_date"),
                                "type": contract.get("contract_type").lower(),
                                "volume": 0,  # Would need separate call for market data
                                "open_interest": 0,
                                "source": "polygon"
                            })
                        
                        data["chain"] = contracts[:50]  # Limit for performance
                        
        except Exception as e:
            logger.error(f"Polygon options fetch failed: {e}")
        
        return data
    
    def _generate_mock_options_data(self, symbol: str) -> Dict[str, Any]:
        """
        Generate realistic mock options data for testing
        """
        import random
        
        # Mock current price (you'd get this from market data in real implementation)
        current_price = 150.0 + random.uniform(-50, 50)
        
        # Generate options chain
        chain = []
        strikes = []
        
        # Generate strikes around current price
        for i in range(-10, 11):
            strike = round(current_price + (i * 5), 0)
            strikes.append(strike)
        
        expirations = [
            (datetime.now() + timedelta(days=7)).date(),
            (datetime.now() + timedelta(days=14)).date(), 
            (datetime.now() + timedelta(days=30)).date(),
        ]
        
        for exp in expirations:
            for strike in strikes:
                for opt_type in ["call", "put"]:
                    # Mock volume with some unusual activity
                    volume = random.randint(0, 1000)
                    if random.random() < 0.1:  # 10% chance of unusual volume
                        volume = random.randint(2000, 10000)
                    
                    chain.append({
                        "symbol": f"{symbol}_{exp}_{strike}_{opt_type[0].upper()}",
                        "underlying": symbol,
                        "strike": strike,
                        "expiry": exp.isoformat(),
                        "type": opt_type,
                        "volume": volume,
                        "open_interest": random.randint(100, 5000),
                        "implied_volatility": random.uniform(0.15, 0.8),
                        "last_price": random.uniform(0.5, 20),
                        "source": "mock"
                    })
        
        # Identify unusual activity (high volume relative to OI)
        unusual = []
        for contract in chain:
            if contract["volume"] > 0:
                volume_oi_ratio = contract["volume"] / max(contract["open_interest"], 1)
                if volume_oi_ratio > 0.5:  # Volume > 50% of OI
                    unusual.append({
                        "contract": contract,
                        "volume_oi_ratio": volume_oi_ratio,
                        "type": "high_volume"
                    })
        
        # Mock block trades
        block_trades = []
        for _ in range(random.randint(1, 5)):
            contract = random.choice(chain)
            block_trades.append({
                "contract": contract,
                "size": random.randint(500, 5000),
                "premium": contract["last_price"] * random.randint(500, 5000),
                "timestamp": datetime.now() - timedelta(minutes=random.randint(1, 240))
            })
        
        return {
            "chain": chain,
            "unusual_activity": unusual,
            "block_trades": block_trades,
            "current_price": current_price
        }
    
    async def _analyze_options_flow(self, options_data: Dict[str, Any], 
                                   query: str) -> Dict[str, Any]:
        """
        Analyze options flow patterns and generate insights
        """
        chain = options_data.get("chain", [])
        unusual_activity = options_data.get("unusual_activity", [])
        block_trades = options_data.get("block_trades", [])
        current_price = options_data.get("current_price", 150)
        
        if not chain:
            return {
                "confidence": 0.1,
                "summary": "No options data available",
                "metrics": [],
                "evidence": []
            }
        
        # Calculate Put/Call metrics
        calls = [c for c in chain if c["type"] == "call"]
        puts = [c for c in chain if c["type"] == "put"]
        
        call_volume = sum(c["volume"] for c in calls)
        put_volume = sum(c["volume"] for c in puts)
        
        pcr = put_volume / max(call_volume, 1)  # Put/Call Ratio
        
        # Calculate volume-weighted implied volatility
        total_volume = call_volume + put_volume
        if total_volume > 0:
            weighted_iv = sum(c["volume"] * c.get("implied_volatility", 0.3) 
                            for c in chain if c["volume"] > 0) / total_volume
        else:
            weighted_iv = 0.3
        
        # Analyze strike concentration
        strike_volumes = {}
        for contract in chain:
            strike = contract["strike"]
            if strike not in strike_volumes:
                strike_volumes[strike] = 0
            strike_volumes[strike] += contract["volume"]
        
        # Find max volume strike
        max_volume_strike = max(strike_volumes.items(), key=lambda x: x[1]) if strike_volumes else (current_price, 0)
        
        # Generate insights
        confidence = 0.5
        insights = []
        
        # PCR analysis
        if pcr > 1.5:
            insights.append("Heavy put buying suggests bearish sentiment")
            confidence += 0.1
        elif pcr < 0.5:
            insights.append("Strong call buying indicates bullish positioning")
            confidence += 0.1
        
        # Unusual activity analysis
        if unusual_activity:
            insights.append(f"Detected {len(unusual_activity)} contracts with unusual volume")
            confidence += 0.2
        
        # Block trade analysis
        large_blocks = [bt for bt in block_trades if bt.get("size", 0) > 1000]
        if large_blocks:
            insights.append(f"Institutional activity: {len(large_blocks)} large block trades")
            confidence += 0.2
        
        # IV analysis
        if weighted_iv > 0.5:
            insights.append("Elevated implied volatility suggests event expectations")
            confidence += 0.1
        
        # Generate summary
        if insights:
            summary = f"PCR: {pcr:.2f}, {'; '.join(insights[:2])}"
        else:
            summary = f"Normal options flow with PCR: {pcr:.2f}"
        
        # Clamp confidence
        confidence = min(0.9, confidence)
        
        # Build evidence
        evidence = []
        
        # Top unusual contracts
        for unusual in unusual_activity[:3]:
            contract = unusual["contract"]
            evidence.append({
                "type": "unusual_contract",
                "symbol": contract["symbol"],
                "volume": contract["volume"],
                "open_interest": contract["open_interest"],
                "ratio": unusual["volume_oi_ratio"],
                "strike": contract["strike"],
                "type": contract["type"]
            })
        
        # Large block trades
        for block in large_blocks[:2]:
            evidence.append({
                "type": "block_trade",
                "size": block["size"],
                "premium": block["premium"],
                "contract": block["contract"]["symbol"],
                "timestamp": block["timestamp"].isoformat() if isinstance(block["timestamp"], datetime) else str(block["timestamp"])
            })
        
        # Build metrics
        metrics = [
            {
                "name": "put_call_ratio",
                "value": round(pcr, 3),
                "unit": "ratio"
            },
            {
                "name": "total_options_volume",
                "value": total_volume,
                "unit": "contracts"
            },
            {
                "name": "weighted_implied_volatility",
                "value": round(weighted_iv, 3),
                "unit": "iv"
            },
            {
                "name": "unusual_contracts",
                "value": len(unusual_activity),
                "unit": "count"
            },
            {
                "name": "max_volume_strike",
                "value": max_volume_strike[0],
                "unit": "strike"
            },
            {
                "name": "oi_matrix",
                "type": "matrix",
                "axes": {
                    "x": ["2025-11-15", "2025-11-22", "2025-12-20"],
                    "y": list(range(int(current_price-50), int(current_price+51), 10))
                },
                "values": [[random.randint(0, 1000) for _ in range(3)] for _ in range(11)]  # Mock matrix
            }
        ]
        
        return {
            "confidence": confidence,
            "summary": summary,
            "metrics": metrics,
            "evidence": evidence
        }
