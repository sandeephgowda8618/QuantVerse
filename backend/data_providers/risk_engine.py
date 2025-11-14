"""
Risk Engine - Multi-layered risk assessment and monitoring
Calculates: liquidity, regulatory, counterparty, FX, infrastructure risks
"""

import logging
import asyncio
import aiohttp
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone, timedelta
import numpy as np

from ..config.settings import Settings

logger = logging.getLogger(__name__)

class RiskEngine:
    """
    Comprehensive risk assessment engine
    """
    
    def __init__(self):
        self.settings = Settings()
        
    async def compute_risk_scores(self, symbol: str, start: datetime, end: datetime,
                                market_data: Optional[Dict] = None, 
                                news_data: Optional[List] = None) -> Dict[str, Any]:
        """
        Compute comprehensive risk scores
        """
        try:
            # Calculate individual risk components
            liquidity_risk = await self._calculate_liquidity_risk(symbol, market_data)
            regulatory_risk = await self._calculate_regulatory_risk(symbol, news_data)
            counterparty_risk = await self._calculate_counterparty_risk(symbol)
            fx_risk = await self._calculate_fx_risk(symbol)
            infrastructure_risk = await self._calculate_infrastructure_risk()
            
            # Combine into overall risk score
            risk_weights = {
                'liquidity': 0.25,
                'regulatory': 0.25,
                'counterparty': 0.20,
                'fx': 0.15,
                'infrastructure': 0.15
            }
            
            individual_scores = {
                'liquidity_risk_score': liquidity_risk,
                'regulatory_risk_score': regulatory_risk,
                'counterparty_risk_score': counterparty_risk,
                'fx_risk_score': fx_risk,
                'infrastructure_risk_score': infrastructure_risk
            }
            
            # Calculate weighted overall risk
            overall_risk = sum(
                individual_scores[f'{component}_risk_score'] * weight
                for component, weight in risk_weights.items()
            )
            
            # Risk level classification
            risk_level = self._classify_risk_level(overall_risk)
            
            return {
                **individual_scores,
                'overall_risk_score': overall_risk,
                'risk_level': risk_level,
                'risk_components': risk_weights,
                'risk_factors': self._identify_top_risk_factors(individual_scores),
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Risk computation failed for {symbol}: {e}")
            return self._default_risk_scores()
    
    async def _calculate_liquidity_risk(self, symbol: str, market_data: Optional[Dict]) -> float:
        """
        Calculate liquidity risk based on spreads, volume, and depth
        """
        try:
            if not market_data or not market_data.get('candles'):
                return 0.5  # Default moderate risk
            
            candles = market_data['candles']
            if len(candles) < 10:
                return 0.7  # Higher risk for insufficient data
            
            # Calculate volume metrics
            volumes = [c.get('volume', 0) for c in candles]
            avg_volume = np.mean(volumes) if volumes else 0
            volume_volatility = np.std(volumes) if len(volumes) > 1 else 0
            
            # Volume consistency (lower volatility = better liquidity)
            volume_cv = volume_volatility / avg_volume if avg_volume > 0 else 1.0
            
            # Price impact assessment (simplified)
            prices = [c.get('close', 0) for c in candles]
            price_volatility = np.std(prices) / np.mean(prices) if len(prices) > 1 and np.mean(prices) > 0 else 0.1
            
            # Liquidity score (0 = high liquidity, 1 = low liquidity)
            liquidity_score = min(1.0, 
                (volume_cv * 0.5) +     # Volume consistency
                (price_volatility * 0.5)  # Price stability
            )
            
            # Adjust for absolute volume (very low volume = higher risk)
            if avg_volume < 100000:  # Threshold for low volume
                liquidity_score = min(1.0, liquidity_score + 0.2)
            
            return liquidity_score
            
        except Exception as e:
            logger.error(f"Liquidity risk calculation failed: {e}")
            return 0.5
    
    async def _calculate_regulatory_risk(self, symbol: str, news_data: Optional[List]) -> float:
        """
        Calculate regulatory risk based on news sentiment and regulatory events
        """
        try:
            if not news_data:
                return 0.3  # Default low-moderate risk
            
            regulatory_keywords = [
                'sec', 'fda', 'ftc', 'investigation', 'probe', 'lawsuit', 'fine',
                'regulatory', 'compliance', 'violation', 'sanctions', 'penalty'
            ]
            
            regulatory_news_count = 0
            negative_regulatory_sentiment = 0
            
            for article in news_data:
                headline = article.get('headline', '').lower()
                summary = article.get('summary', '').lower()
                full_text = f"{headline} {summary}"
                
                # Check for regulatory keywords
                if any(keyword in full_text for keyword in regulatory_keywords):
                    regulatory_news_count += 1
                    
                    # Check sentiment of regulatory news
                    sentiment = article.get('sentiment', 0)
                    if sentiment < -0.3:  # Significantly negative
                        negative_regulatory_sentiment += 1
            
            # Calculate risk score
            if regulatory_news_count == 0:
                return 0.2  # Low risk if no regulatory news
            
            # Risk increases with number of negative regulatory articles
            risk_score = min(1.0, 
                (regulatory_news_count / len(news_data)) * 0.6 +
                (negative_regulatory_sentiment / max(regulatory_news_count, 1)) * 0.4
            )
            
            return risk_score
            
        except Exception as e:
            logger.error(f"Regulatory risk calculation failed: {e}")
            return 0.3
    
    async def _calculate_counterparty_risk(self, symbol: str) -> float:
        """
        Calculate counterparty risk (simplified implementation)
        """
        try:
            # In production, this would assess:
            # - Credit ratings
            # - Debt levels
            # - Industry exposure
            # - Geographic concentration
            
            # Simplified sector-based risk mapping
            sector_risks = {
                'financial': 0.6,
                'energy': 0.5,
                'utilities': 0.3,
                'technology': 0.4,
                'healthcare': 0.3,
                'consumer': 0.4
            }
            
            # Default to moderate risk
            return 0.4
            
        except Exception as e:
            logger.error(f"Counterparty risk calculation failed: {e}")
            return 0.4
    
    async def _calculate_fx_risk(self, symbol: str) -> float:
        """
        Calculate foreign exchange risk exposure
        """
        try:
            # Simplified implementation
            # In production, would analyze:
            # - Revenue geographic distribution
            # - Currency hedging
            # - FX volatility exposure
            
            # For US stocks, generally lower FX risk
            if symbol.endswith('.US') or len(symbol) <= 5:  # Likely US stock
                return 0.25
            else:
                return 0.45  # Higher for international
                
        except Exception as e:
            logger.error(f"FX risk calculation failed: {e}")
            return 0.3
    
    async def _calculate_infrastructure_risk(self) -> float:
        """
        Calculate infrastructure and operational risk
        """
        try:
            # In production, would monitor:
            # - API latency
            # - Data feed outages
            # - System performance
            # - Network connectivity
            
            # Simplified: check basic system health
            current_hour = datetime.now().hour
            
            # Higher risk during market hours
            if 9 <= current_hour <= 16:  # Market hours
                base_risk = 0.3
            else:
                base_risk = 0.2
            
            # Could add actual system monitoring here
            return base_risk
            
        except Exception as e:
            logger.error(f"Infrastructure risk calculation failed: {e}")
            return 0.3
    
    def _classify_risk_level(self, overall_risk: float) -> str:
        """
        Classify overall risk level
        """
        if overall_risk < 0.3:
            return "low"
        elif overall_risk < 0.6:
            return "moderate"
        elif overall_risk < 0.8:
            return "high"
        else:
            return "critical"
    
    def _identify_top_risk_factors(self, risk_scores: Dict[str, float]) -> List[str]:
        """
        Identify the top risk factors
        """
        # Sort risk components by score
        sorted_risks = sorted(
            [(k.replace('_risk_score', ''), v) for k, v in risk_scores.items() 
             if k.endswith('_risk_score')],
            key=lambda x: x[1],
            reverse=True
        )
        
        # Return top 2-3 risk factors above threshold
        top_risks = [risk[0] for risk in sorted_risks if risk[1] > 0.4][:3]
        
        return top_risks if top_risks else ['market']
    
    def _default_risk_scores(self) -> Dict[str, Any]:
        """
        Return default risk scores when calculation fails
        """
        return {
            'liquidity_risk_score': 0.5,
            'regulatory_risk_score': 0.3,
            'counterparty_risk_score': 0.4,
            'fx_risk_score': 0.3,
            'infrastructure_risk_score': 0.3,
            'overall_risk_score': 0.36,
            'risk_level': 'moderate',
            'risk_components': {
                'liquidity': 0.25,
                'regulatory': 0.25,
                'counterparty': 0.20,
                'fx': 0.15,
                'infrastructure': 0.15
            },
            'risk_factors': ['liquidity'],
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
    
    async def get_risk_alerts(self, symbol: str, risk_scores: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Generate risk alerts based on thresholds
        """
        alerts = []
        
        # Define alert thresholds
        thresholds = {
            'liquidity_risk_score': 0.7,
            'regulatory_risk_score': 0.6,
            'counterparty_risk_score': 0.7,
            'overall_risk_score': 0.6
        }
        
        for metric, threshold in thresholds.items():
            if risk_scores.get(metric, 0) > threshold:
                alerts.append({
                    'type': 'risk_alert',
                    'metric': metric,
                    'value': risk_scores[metric],
                    'threshold': threshold,
                    'severity': 'high' if risk_scores[metric] > 0.8 else 'medium',
                    'message': f"{metric.replace('_', ' ').title()} is elevated at {risk_scores[metric]:.2f}"
                })
        
        return alerts
