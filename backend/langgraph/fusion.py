"""
LangGraph Fusion Node - Combines agent outputs with attribution
Implements sophisticated evidence ranking and contradiction detection
"""

import logging
from typing import Dict, List, Any
from .schema import OrchestratorState, AgentOutput

logger = logging.getLogger(__name__)

class FusionNode:
    """
    Stage 3: Fusion and attribution layer
    Merges all agent outputs with sophisticated attribution and contradiction detection
    """
    
    def __init__(self):
        # Agent reliability weights (can be tuned based on performance)
        self.agent_reliability = {
            'market': 0.9,    # High reliability for quantitative data
            'news': 0.8,      # Good reliability for news events
            'social': 0.6,    # Medium reliability due to noise
            'options': 0.85,  # High reliability for institutional signals
            'macro': 0.75,    # Good reliability for macro events
            'risk': 0.9,      # High reliability for risk metrics
            'db_rag': 0.85    # High reliability for curated content
        }
        
        # Evidence type weights
        self.evidence_weights = {
            'quantitative': 1.0,
            'news_event': 0.8,
            'social_signal': 0.6,
            'institutional': 0.9,
            'regulatory': 0.85,
            'historical': 0.7
        }

    async def run(self, state: OrchestratorState) -> OrchestratorState:
        """
        Main fusion logic:
        1. Validate and process agent outputs
        2. Calculate attribution weights
        3. Detect contradictions
        4. Generate fusion summary
        """
        try:
            if not state.agent_outputs:
                logger.warning("No agent outputs to fuse")
                state.fusion_summary = "No agent data available for analysis"
                state.overall_confidence = 0.0
                return state
            
            # Step 1: Calculate attribution weights
            state.attribution = self._calculate_attribution(state.agent_outputs)
            
            # Step 2: Detect contradictions
            state.contradictions = self._detect_contradictions(state.agent_outputs)
            
            # Step 3: Calculate overall confidence
            state.overall_confidence = self._calculate_overall_confidence(
                state.agent_outputs, state.attribution
            )
            
            # Step 4: Generate fusion summary
            state.fusion_summary = self._generate_fusion_summary(
                state.agent_outputs, state.attribution, state.contradictions
            )
            
            logger.info(f"Fusion complete. Confidence: {state.overall_confidence:.2f}, "
                       f"Contradictions: {len(state.contradictions)}")
            
            return state
            
        except Exception as e:
            logger.error(f"Fusion error: {e}")
            state.fusion_summary = f"Fusion failed: {str(e)}"
            state.overall_confidence = 0.0
            return state

    def _calculate_attribution(self, agent_outputs: List[Dict]) -> Dict[str, float]:
        """
        Calculate how much each agent contributes to the final explanation
        Based on confidence, reliability, and evidence quality
        """
        attribution = {}
        total_weight = 0.0
        
        for output in agent_outputs:
            agent_name = output.get('agent_name', 'unknown')
            confidence = output.get('confidence', 0.0)
            evidence_count = len(output.get('evidence', []))
            metrics_count = len(output.get('metrics', []))
            
            # Base weight from agent reliability
            reliability = self.agent_reliability.get(agent_name, 0.5)
            
            # Adjust for confidence and evidence quality
            evidence_quality = min(1.0, (evidence_count + metrics_count) / 5.0)  # Normalize to 0-1
            
            weight = reliability * confidence * evidence_quality
            attribution[agent_name] = weight
            total_weight += weight
        
        # Normalize to sum to 1.0
        if total_weight > 0:
            for agent in attribution:
                attribution[agent] /= total_weight
        
        return attribution

    def _detect_contradictions(self, agent_outputs: List[Dict]) -> List[str]:
        """
        Detect contradictions between agent findings
        """
        contradictions = []
        
        # Extract key metrics for comparison
        market_sentiment = None
        news_sentiment = None
        social_sentiment = None
        
        for output in agent_outputs:
            agent_name = output.get('agent_name')
            
            if agent_name == 'market':
                # Look for price direction indicators
                metrics = output.get('metrics', [])
                for metric in metrics:
                    if metric.get('name') == 'price_change_pct':
                        market_sentiment = 'positive' if metric.get('value', 0) > 0 else 'negative'
            
            elif agent_name == 'news':
                # Look for news sentiment
                metrics = output.get('metrics', [])
                for metric in metrics:
                    if metric.get('name') == 'average_sentiment':
                        sentiment_val = metric.get('value', 0)
                        news_sentiment = 'positive' if sentiment_val > 0.1 else 'negative' if sentiment_val < -0.1 else 'neutral'
            
            elif agent_name == 'social':
                # Look for social sentiment
                metrics = output.get('metrics', [])
                for metric in metrics:
                    if metric.get('name') == 'sentiment_timeseries':
                        # Get latest sentiment
                        points = metric.get('points', [])
                        if points:
                            latest = points[-1].get('sentiment', 0)
                            social_sentiment = 'positive' if latest > 0.1 else 'negative' if latest < -0.1 else 'neutral'
        
        # Check for contradictions
        if market_sentiment and news_sentiment:
            if market_sentiment != news_sentiment and news_sentiment != 'neutral':
                contradictions.append(f"Market direction ({market_sentiment}) contradicts news sentiment ({news_sentiment})")
        
        if news_sentiment and social_sentiment:
            if news_sentiment != social_sentiment and news_sentiment != 'neutral' and social_sentiment != 'neutral':
                contradictions.append(f"News sentiment ({news_sentiment}) differs from social sentiment ({social_sentiment})")
        
        # Check for confidence contradictions
        high_conf_findings = []
        for output in agent_outputs:
            if output.get('confidence', 0) > 0.8:
                high_conf_findings.append({
                    'agent': output.get('agent_name'),
                    'finding': output.get('key_finding', '')
                })
        
        # Look for contradictory high-confidence findings
        if len(high_conf_findings) > 1:
            bearish_keywords = ['drop', 'fall', 'decline', 'negative', 'down', 'sell']
            bullish_keywords = ['rise', 'gain', 'increase', 'positive', 'up', 'buy']
            
            bearish_count = 0
            bullish_count = 0
            
            for finding in high_conf_findings:
                finding_text = finding['finding'].lower()
                if any(word in finding_text for word in bearish_keywords):
                    bearish_count += 1
                elif any(word in finding_text for word in bullish_keywords):
                    bullish_count += 1
            
            if bearish_count > 0 and bullish_count > 0:
                contradictions.append(f"Mixed signals: {bearish_count} bearish vs {bullish_count} bullish high-confidence findings")
        
        return contradictions

    def _calculate_overall_confidence(self, agent_outputs: List[Dict], attribution: Dict[str, float]) -> float:
        """
        Calculate overall confidence based on attribution-weighted agent confidences
        """
        if not agent_outputs or not attribution:
            return 0.0
        
        weighted_confidence = 0.0
        
        for output in agent_outputs:
            agent_name = output.get('agent_name', '')
            agent_confidence = output.get('confidence', 0.0)
            agent_weight = attribution.get(agent_name, 0.0)
            
            weighted_confidence += agent_confidence * agent_weight
        
        # Apply penalty for contradictions
        contradiction_penalty = len(self._detect_contradictions(agent_outputs)) * 0.1
        final_confidence = max(0.0, min(1.0, weighted_confidence - contradiction_penalty))
        
        return final_confidence

    def _generate_fusion_summary(self, 
                                agent_outputs: List[Dict], 
                                attribution: Dict[str, float],
                                contradictions: List[str]) -> str:
        """
        Generate a concise summary of the fusion process
        """
        try:
            # Get top contributing agents
            top_agents = sorted(attribution.items(), key=lambda x: x[1], reverse=True)[:3]
            
            summary_parts = []
            
            # Primary drivers
            if top_agents:
                primary_agent = top_agents[0][0]
                primary_weight = top_agents[0][1]
                
                # Find the primary finding
                primary_finding = "analysis indicates mixed signals"
                for output in agent_outputs:
                    if output.get('agent_name') == primary_agent:
                        primary_finding = output.get('key_finding', primary_finding)
                        break
                
                summary_parts.append(f"Primary driver: {primary_agent} ({primary_weight:.1%}) - {primary_finding}")
            
            # Supporting evidence
            if len(top_agents) > 1:
                supporting_agents = [f"{agent} ({weight:.1%})" for agent, weight in top_agents[1:]]
                summary_parts.append(f"Supporting evidence from: {', '.join(supporting_agents)}")
            
            # Contradictions warning
            if contradictions:
                summary_parts.append(f"⚠️ {len(contradictions)} contradiction(s) detected")
            
            return " | ".join(summary_parts)
            
        except Exception as e:
            logger.error(f"Error generating fusion summary: {e}")
            return "Fusion summary generation failed"
