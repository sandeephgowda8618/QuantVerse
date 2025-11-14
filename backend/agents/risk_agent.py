"""
Risk Agent - Multi-layered risk assessment
Analyzes liquidity, regulatory, counterparty, and infrastructure risks
"""

import logging
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, timezone
import random

from ..langgraph.schema import AgentOutput
from ..config.settings import Settings
from ..rag_engine.risk_mode.risk_pipeline import RiskAssessmentPipeline
from ..db.postgres_handler import PostgresHandler
from ..rag_engine.vector_store import ChromaVectorStore
from ..rag_engine.llm_manager import LLMManager

logger = logging.getLogger(__name__)

class RiskAgent:
    """
    Risk Agent - Comprehensive multi-layered risk assessment
    """
    
    def __init__(self):
        self.settings = Settings()
        
        # Initialize RAG pipeline for risk assessment
        try:
            from ..rag_engine.risk_mode.risk_cache import RiskCacheManager
            self.vector_store = ChromaVectorStore()
            self.db_manager = PostgresHandler()
            self.cache_manager = RiskCacheManager()
            self.risk_pipeline = RiskAssessmentPipeline(
                self.vector_store, 
                self.db_manager, 
                self.cache_manager
            )
        except Exception as e:
            logger.warning(f"RAG pipeline not available: {e}")
            self.risk_pipeline = None
        
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Main execution method for risk assessment
        """
        try:
            logger.info(f"RiskAgent analyzing {symbol} for query: {query}")
            
            # Set default time window
            if not end_time:
                end_time = datetime.now(timezone.utc)
            if not start_time:
                start_time = end_time - timedelta(hours=1)  # Default: last hour
            
            # Fetch risk data
            risk_data = await self._fetch_risk_data(symbol, start_time, end_time)
            
            # Analyze risk factors
            analysis = await self._analyze_risk_factors(risk_data, query)
            
            # Enhance with RAG insights if available
            if self.risk_pipeline:
                try:
                    rag_result = await self.risk_pipeline.assess_risk(
                        query=f"Assess comprehensive risk for {symbol}",
                        params={"ticker": symbol, "risk_type": "comprehensive"}
                    )
                    if rag_result and rag_result.get("confidence", 0) > 0.3:
                        analysis["rag_insight"] = rag_result.get("response", "")
                        analysis["confidence"] = max(analysis["confidence"], rag_result.get("confidence", 0))
                except Exception as e:
                    logger.warning(f"RAG enhancement failed: {e}")
            
            # Build response
            return AgentOutput(
                agent_name="risk",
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
            logger.error(f"RiskAgent failed for {symbol}: {e}")
            return AgentOutput(
                agent_name="risk",
                confidence=0.1,
                key_finding=f"Risk analysis failed: {str(e)}",
                metrics=[],
                evidence=[]
            )
    
    async def _fetch_risk_data(self, symbol: str, start_time: datetime, 
                              end_time: datetime) -> Dict[str, Any]:
        """
        Fetch comprehensive risk data
        """
        risk_data = {
            "liquidity_metrics": {},
            "regulatory_alerts": [],
            "counterparty_exposure": {},
            "fx_sensitivity": {},
            "infrastructure_status": {},
            "market_stress": {}
        }
        
        try:
            # For now, generate mock risk data
            # In production, this would fetch from various risk systems
            risk_data = self._generate_mock_risk_data(symbol)
            
        except Exception as e:
            logger.error(f"Error fetching risk data for {symbol}: {e}")
            risk_data = self._generate_mock_risk_data(symbol)
        
        return risk_data
    
    def _generate_mock_risk_data(self, symbol: str) -> Dict[str, Any]:
        """
        Generate realistic mock risk data
        """
        # Liquidity metrics
        liquidity_metrics = {
            "bid_ask_spread": random.uniform(0.01, 0.05),
            "market_depth": random.uniform(0.5, 1.5),
            "impact_cost": random.uniform(0.02, 0.15),
            "turnover_ratio": random.uniform(0.1, 2.0),
            "liquidity_score": random.uniform(0.3, 0.9)
        }
        
        # Regulatory alerts
        regulatory_alerts = []
        if random.random() < 0.3:  # 30% chance of regulatory alert
            regulatory_alerts.append({
                "type": "compliance_review",
                "severity": random.choice(["low", "medium", "high"]),
                "description": f"Regulatory review initiated for {symbol}",
                "timestamp": datetime.now() - timedelta(hours=random.randint(1, 48))
            })
        
        # Counterparty exposure
        counterparty_exposure = {
            "total_exposure": random.uniform(1000000, 10000000),
            "max_single_exposure": random.uniform(100000, 2000000),
            "concentration_ratio": random.uniform(0.1, 0.4),
            "credit_quality_score": random.uniform(0.6, 0.95)
        }
        
        # FX sensitivity
        fx_sensitivity = {
            "usd_eur": random.uniform(-0.1, 0.1),
            "usd_gbp": random.uniform(-0.05, 0.05),
            "usd_jpy": random.uniform(-0.02, 0.02),
            "total_fx_var": random.uniform(0.01, 0.08)
        }
        
        # Infrastructure status
        infrastructure_status = {
            "system_health": random.choice(["green", "yellow", "red"]),
            "latency_ms": random.uniform(1, 50),
            "uptime_pct": random.uniform(99.5, 100.0),
            "error_rate": random.uniform(0, 0.01)
        }
        
        # Market stress indicators
        market_stress = {
            "vix_level": random.uniform(15, 35),
            "credit_spread": random.uniform(50, 200),
            "correlation_breakdown": random.choice([True, False]),
            "flight_to_quality": random.choice([True, False])
        }
        
        return {
            "liquidity_metrics": liquidity_metrics,
            "regulatory_alerts": regulatory_alerts,
            "counterparty_exposure": counterparty_exposure,
            "fx_sensitivity": fx_sensitivity,
            "infrastructure_status": infrastructure_status,
            "market_stress": market_stress
        }
    
    async def _analyze_risk_factors(self, risk_data: Dict[str, Any], 
                                   query: str) -> Dict[str, Any]:
        """
        Analyze all risk factors and generate comprehensive assessment
        """
        liquidity = risk_data.get("liquidity_metrics", {})
        regulatory = risk_data.get("regulatory_alerts", [])
        counterparty = risk_data.get("counterparty_exposure", {})
        fx = risk_data.get("fx_sensitivity", {})
        infrastructure = risk_data.get("infrastructure_status", {})
        market_stress = risk_data.get("market_stress", {})
        
        # Calculate individual risk scores (0-1, where 1 is highest risk)
        liquidity_risk = self._calculate_liquidity_risk(liquidity)
        regulatory_risk = self._calculate_regulatory_risk(regulatory)
        counterparty_risk = self._calculate_counterparty_risk(counterparty)
        fx_risk = self._calculate_fx_risk(fx)
        infrastructure_risk = self._calculate_infrastructure_risk(infrastructure)
        market_risk = self._calculate_market_risk(market_stress)
        
        # Calculate overall risk score (weighted average)
        weights = {
            "liquidity": 0.25,
            "regulatory": 0.20,
            "counterparty": 0.15,
            "fx": 0.15,
            "infrastructure": 0.10,
            "market": 0.15
        }
        
        overall_risk = (
            liquidity_risk * weights["liquidity"] +
            regulatory_risk * weights["regulatory"] +
            counterparty_risk * weights["counterparty"] +
            fx_risk * weights["fx"] +
            infrastructure_risk * weights["infrastructure"] +
            market_risk * weights["market"]
        )
        
        # Determine confidence based on data quality and risk level
        confidence = 0.7
        if overall_risk > 0.7:
            confidence = 0.9  # High confidence in high risk
        elif overall_risk < 0.3:
            confidence = 0.8  # High confidence in low risk
        
        # Generate key findings
        risk_factors = []
        if liquidity_risk > 0.6:
            risk_factors.append(f"liquidity (score: {liquidity_risk:.2f})")
        if regulatory_risk > 0.6:
            risk_factors.append(f"regulatory (score: {regulatory_risk:.2f})")
        if counterparty_risk > 0.6:
            risk_factors.append(f"counterparty (score: {counterparty_risk:.2f})")
        if fx_risk > 0.6:
            risk_factors.append(f"FX (score: {fx_risk:.2f})")
        if infrastructure_risk > 0.6:
            risk_factors.append(f"infrastructure (score: {infrastructure_risk:.2f})")
        if market_risk > 0.6:
            risk_factors.append(f"market stress (score: {market_risk:.2f})")
        
        if risk_factors:
            summary = f"Elevated risk in: {', '.join(risk_factors[:3])}"
        elif overall_risk > 0.5:
            summary = f"Moderate overall risk (score: {overall_risk:.2f})"
        else:
            summary = f"Low overall risk across all factors (score: {overall_risk:.2f})"
        
        # Build evidence
        evidence = []
        
        # High-risk factors
        if liquidity_risk > 0.6:
            evidence.append({
                "type": "liquidity_alert",
                "risk_score": liquidity_risk,
                "spread": liquidity.get("bid_ask_spread", 0),
                "impact_cost": liquidity.get("impact_cost", 0)
            })
        
        if regulatory and regulatory_risk > 0.5:
            for alert in regulatory[:2]:
                evidence.append({
                    "type": "regulatory_alert",
                    "severity": alert.get("severity"),
                    "description": alert.get("description"),
                    "timestamp": alert.get("timestamp", datetime.now()).isoformat() if isinstance(alert.get("timestamp"), datetime) else str(alert.get("timestamp"))
                })
        
        if infrastructure_risk > 0.5:
            evidence.append({
                "type": "infrastructure_issue",
                "status": infrastructure.get("system_health"),
                "latency": infrastructure.get("latency_ms"),
                "uptime": infrastructure.get("uptime_pct")
            })
        
        # Build metrics for visualization
        metrics = [
            {
                "name": "overall_risk_score",
                "value": round(overall_risk, 3),
                "unit": "0-1"
            },
            {
                "name": "liquidity_risk_score",
                "value": round(liquidity_risk, 3),
                "unit": "0-1"
            },
            {
                "name": "regulatory_risk_score",
                "value": round(regulatory_risk, 3),
                "unit": "0-1"
            },
            {
                "name": "counterparty_risk_score",
                "value": round(counterparty_risk, 3),
                "unit": "0-1"
            },
            {
                "name": "fx_risk_score",
                "value": round(fx_risk, 3),
                "unit": "0-1"
            },
            {
                "name": "infrastructure_risk_score",
                "value": round(infrastructure_risk, 3),
                "unit": "0-1"
            },
            {
                "name": "market_risk_score",
                "value": round(market_risk, 3),
                "unit": "0-1"
            }
        ]
        
        return {
            "confidence": confidence,
            "summary": summary,
            "metrics": metrics,
            "evidence": evidence
        }
    
    def _calculate_liquidity_risk(self, liquidity: Dict[str, Any]) -> float:
        """Calculate liquidity risk score"""
        spread = liquidity.get("bid_ask_spread", 0.02)
        impact_cost = liquidity.get("impact_cost", 0.05)
        liquidity_score = liquidity.get("liquidity_score", 0.7)
        
        # Higher spread and impact cost = higher risk
        # Lower liquidity score = higher risk
        risk = (spread * 10 + impact_cost * 5 + (1 - liquidity_score)) / 3
        return min(1.0, max(0.0, risk))
    
    def _calculate_regulatory_risk(self, regulatory: List[Dict[str, Any]]) -> float:
        """Calculate regulatory risk score"""
        if not regulatory:
            return 0.2  # Base regulatory risk
        
        severity_weights = {"low": 0.3, "medium": 0.6, "high": 1.0}
        total_risk = sum(severity_weights.get(alert.get("severity", "low"), 0.3) for alert in regulatory)
        
        # Normalize and add base risk
        return min(1.0, 0.2 + total_risk / len(regulatory))
    
    def _calculate_counterparty_risk(self, counterparty: Dict[str, Any]) -> float:
        """Calculate counterparty risk score"""
        concentration = counterparty.get("concentration_ratio", 0.2)
        credit_quality = counterparty.get("credit_quality_score", 0.8)
        
        # Higher concentration and lower credit quality = higher risk
        risk = (concentration + (1 - credit_quality)) / 2
        return min(1.0, max(0.1, risk))
    
    def _calculate_fx_risk(self, fx: Dict[str, Any]) -> float:
        """Calculate FX risk score"""
        total_var = fx.get("total_fx_var", 0.03)
        
        # Higher VaR = higher risk
        risk = total_var * 10  # Scale to 0-1
        return min(1.0, max(0.0, risk))
    
    def _calculate_infrastructure_risk(self, infrastructure: Dict[str, Any]) -> float:
        """Calculate infrastructure risk score"""
        health = infrastructure.get("system_health", "green")
        latency = infrastructure.get("latency_ms", 10)
        uptime = infrastructure.get("uptime_pct", 99.9)
        error_rate = infrastructure.get("error_rate", 0.001)
        
        # Health status mapping
        health_risk = {"green": 0.1, "yellow": 0.5, "red": 1.0}.get(health, 0.3)
        
        # Latency risk (normalize)
        latency_risk = min(1.0, latency / 100)
        
        # Uptime risk
        uptime_risk = max(0.0, (100 - uptime) / 10)
        
        # Error rate risk
        error_risk = min(1.0, error_rate * 1000)
        
        return (health_risk + latency_risk + uptime_risk + error_risk) / 4
    
    def _calculate_market_risk(self, market_stress: Dict[str, Any]) -> float:
        """Calculate market stress risk score"""
        vix = market_stress.get("vix_level", 20)
        credit_spread = market_stress.get("credit_spread", 100)
        correlation_breakdown = market_stress.get("correlation_breakdown", False)
        flight_to_quality = market_stress.get("flight_to_quality", False)
        
        # VIX risk (normalize around 20)
        vix_risk = min(1.0, max(0.0, (vix - 15) / 25))
        
        # Credit spread risk (normalize around 100bp)
        spread_risk = min(1.0, max(0.0, (credit_spread - 50) / 150))
        
        # Boolean indicators
        correlation_risk = 0.3 if correlation_breakdown else 0.0
        flight_risk = 0.2 if flight_to_quality else 0.0
        
        return (vix_risk + spread_risk + correlation_risk + flight_risk) / 4
