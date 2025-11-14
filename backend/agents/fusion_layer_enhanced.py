"""
Stage 3: Fusion Layer - LLM Final Answer with Attribution
This stage merges BaseContext + DynamicContext and generates the final response
"""

import logging
import json
from typing import Dict, List, Optional, Any
from datetime import datetime

from ..rag_engine.llm_manager import LLMManager

logger = logging.getLogger(__name__)

class FusionLayer:
    """
    Stage 3: Fusion and final answer generation
    Merges DB insights with live data and creates attributed final response
    """
    
    def __init__(self):
        self.llm_manager = LLMManager()
        
        # Attribution weights (can be tuned)
        self.default_weights = {
            'market': 0.40,
            'news': 0.30,
            'social': 0.10,
            'macro': 0.20
        }
        
        logger.info("FusionLayer initialized with enhanced model control")
    
    async def execute_fusion(self, base_context: Dict[str, Any], 
                           dynamic_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Fusion Node: Merge BaseContext + DynamicContext with sophisticated control
        
        Returns:
            Unified analysis with attribution and confidence
        """
        try:
            # Calculate sophisticated attribution weights
            attribution = self._calculate_enhanced_attribution(base_context, dynamic_context)
            
            # Merge insights with contradiction detection
            merged_insights = self._merge_insights_enhanced(base_context, dynamic_context, attribution)
            
            # Generate final LLM response with strict model controls
            final_response = await self._generate_final_response_enhanced(
                base_context, dynamic_context, merged_insights, attribution
            )
            
            # Calculate overall confidence with evidence ranking
            overall_confidence = self._calculate_overall_confidence_enhanced(
                base_context, dynamic_context, attribution
            )
            
            # Create enhanced visuals payload
            visuals_payload = self._create_visuals_payload_enhanced(
                base_context, dynamic_context
            )
            
            fusion_result = {
                'answer': {
                    'headline': final_response.get('headline', 'Analysis Complete'),
                    'body': final_response.get('body', ''),
                    'key_points': final_response.get('key_points', []),
                    'risk_score': final_response.get('risk_score', 0.5),
                    'attribution_summary': final_response.get('attribution_summary', '')
                },
                'db_context': {
                    'summary': self._summarize_db_context(base_context),
                    'evidence': self._extract_db_evidence(base_context),
                    'modules_executed': base_context.get('modules_executed', [])
                },
                'live_tools': {
                    'market': dynamic_context.get('live_market', {}),
                    'news': dynamic_context.get('live_news', {}),
                    'social': dynamic_context.get('live_social', {}),
                    'options': dynamic_context.get('live_options', {}),
                    'macro': dynamic_context.get('live_macro', {}),
                    'evidence_ranking': dynamic_context.get('evidence_ranking', {}),
                    'tools_activated': dynamic_context.get('tool_activation', {})
                },
                'fusion': {
                    'attribution': attribution,
                    'confidence': overall_confidence,
                    'contradictions': merged_insights.get('contradictions', []),
                    'consensus_points': merged_insights.get('consensus_points', []),
                    'resolution_strategy': merged_insights.get('resolution_strategy', ''),
                    'fallback_used': dynamic_context.get('fallback_used', [])
                },
                'visuals_payload': visuals_payload,
                'timestamp': datetime.now().isoformat()
            }
            
            logger.info(f"Enhanced fusion completed. Confidence: {overall_confidence:.2f}")
            
            return fusion_result
            
        except Exception as e:
            logger.error(f"Fusion execution failed: {e}")
            return self._create_error_response(str(e))
    
    def _calculate_enhanced_attribution(self, base_context: Dict, dynamic_context: Dict) -> Dict[str, float]:
        """Calculate enhanced attribution weights based on data quality, recency, and reliability"""
        attribution = self.default_weights.copy()
        
        # Get tool execution data
        tools_executed = dynamic_context.get('tools_executed', [])
        tools_confidence = dynamic_context.get('tools_confidence', 0.0)
        base_confidence = base_context.get('base_confidence', 0.0)
        evidence_ranking = dynamic_context.get('evidence_ranking', {})
        fallback_used = dynamic_context.get('fallback_used', [])
        
        # Adjust weights based on evidence ranking
        for tool, ranking in evidence_ranking.items():
            if tool == 'market_data' and 'market_data' in tools_executed:
                overall_score = ranking.get('overall_score', 0.5)
                attribution['market'] *= (0.5 + overall_score)  # 0.5x to 1.5x multiplier
            elif tool == 'news' and 'news' in tools_executed:
                overall_score = ranking.get('overall_score', 0.5)
                attribution['news'] *= (0.5 + overall_score)
        
        # Penalty for fallback usage
        for tool in fallback_used:
            if tool == 'market_data':
                attribution['market'] *= 0.7
            elif tool in attribution:
                attribution[tool] *= 0.6
        
        # Reduce weights for non-executed tools
        if 'market_data' not in tools_executed:
            attribution['market'] *= 0.3
        if 'news' not in tools_executed:
            attribution['news'] *= 0.3
        if 'social' not in tools_executed:
            attribution['social'] *= 0.2  # Less critical
        if 'macro' not in tools_executed:
            attribution['macro'] *= 0.4
        
        # Boost DB weight if tools failed
        if tools_confidence < 0.5 and base_confidence > 0.5:
            # Redistribute to all tools proportionally
            boost_factor = 1 + (0.5 - tools_confidence)
            for key in attribution:
                attribution[key] *= boost_factor
        
        # Normalize weights
        total_weight = sum(attribution.values())
        if total_weight > 0:
            attribution = {k: v/total_weight for k, v in attribution.items()}
        
        return attribution
    
    def _merge_insights_enhanced(self, base_context: Dict, dynamic_context: Dict, 
                                attribution: Dict) -> Dict[str, Any]:
        """Enhanced insight merging with sophisticated contradiction detection"""
        
        consensus_points = []
        contradictions = []
        resolution_strategy = ""
        
        # Extract insights
        db_insights = base_context.get('db_insights', {})
        live_market = dynamic_context.get('live_market', {})
        live_news = dynamic_context.get('live_news', {})
        live_social = dynamic_context.get('live_social', {})
        live_options = dynamic_context.get('live_options', {})
        tool_contradictions = dynamic_context.get('contradictions_detected', [])
        
        # DB vs Live contradictions
        if db_insights and live_news:
            db_sentiment = self._extract_sentiment_from_db(db_insights)
            news_sentiment = live_news.get('sentiment_score', 0.5)
            
            if abs(db_sentiment - news_sentiment) < 0.15:
                consensus_points.append(f"Historical patterns align with current news sentiment (~{(db_sentiment + news_sentiment)/2:.1f})")
            elif abs(db_sentiment - news_sentiment) > 0.3:
                contradictions.append(f"Historical sentiment ({db_sentiment:.2f}) contradicts current news sentiment ({news_sentiment:.2f})")
        
        # Market vs News contradictions
        market_change = live_market.get('change_pct', 0)
        news_sentiment = live_news.get('sentiment_score', 0.5)
        
        if market_change > 2.0 and news_sentiment < 0.4:
            contradictions.append(f"Market rising {market_change:.1f}% despite negative news sentiment ({news_sentiment:.2f})")
        elif market_change < -2.0 and news_sentiment > 0.6:
            contradictions.append(f"Market falling {market_change:.1f}% despite positive news sentiment ({news_sentiment:.2f})")
        
        # Add tool-level contradictions
        contradictions.extend(tool_contradictions)
        
        # Resolution strategy based on contradictions
        if len(contradictions) == 0:
            resolution_strategy = "All sources align - high confidence analysis"
        elif len(contradictions) <= 2:
            resolution_strategy = "Minor contradictions resolved by preferring real-time data"
        else:
            resolution_strategy = "Multiple contradictions detected - analysis includes uncertainty"
        
        # Social vs News alignment
        if live_social and live_news:
            social_sentiment = live_social.get('sentiment_score', 0.5)
            if abs(news_sentiment - social_sentiment) < 0.2:
                consensus_points.append(f"Social and news sentiment converge ({social_sentiment:.2f} vs {news_sentiment:.2f})")
        
        return {
            'consensus_points': consensus_points,
            'contradictions': contradictions,
            'resolution_strategy': resolution_strategy,
            'total_contradictions': len(contradictions),
            'confidence_impact': max(0.0, 1.0 - len(contradictions) * 0.1)  # Reduce confidence by 10% per contradiction
        }
    
    async def _generate_final_response_enhanced(self, base_context: Dict, dynamic_context: Dict,
                                               merged_insights: Dict, attribution: Dict) -> Dict[str, Any]:
        """Generate final LLM response with enhanced model control prompts"""
        
        # Build comprehensive prompt with attribution details
        prompt = self._build_enhanced_fusion_prompt(
            base_context, dynamic_context, merged_insights, attribution
        )
        
        system_prompt = """STAGE 3: FUSION LAYER - FINANCIAL INTELLIGENCE SYNTHESIS

        CRITICAL BEHAVIORAL CONTROLS:
        - You are the final analysis stage combining historical DB insights with live market data
        - PREFER REAL-TIME DATA when contradictions exist between historical and live sources
        - Provide ATTRIBUTION for every claim using [Source: confidence/score] format
        - Include CONFIDENCE LEVELS for major statements
        - Structure response as explanatory, predictive, and risk-aware analysis
        - Flag contradictions explicitly and explain how you resolved them
        - Be specific about data recency and reliability
        
        RESPONSE REQUIREMENTS (JSON format):
        {
            "headline": "Clear, actionable summary (max 100 chars)",
            "body": "2-3 paragraphs with attributed analysis including [Source: X] tags",
            "key_points": [
                "Point 1 with confidence (0.0-1.0) [Source: Y]",
                "Point 2 with confidence [Source: Z]",
                "..."
            ],
            "risk_score": 0.0-1.0,
            "attribution_summary": "Brief summary of key sources and their reliability"
        }
        
        ATTRIBUTION FORMAT EXAMPLES:
        - [DB-Risk: 0.8] for database risk insights with confidence
        - [Live-Market: 2024-11-14 15:30] for real-time market data with timestamp
        - [Live-News: sentiment=0.7] for news analysis with sentiment score
        - [Live-Options: flow=unusual] for options flow signals
        - [Consensus: DB+Live] when sources align
        - [Contradiction Resolved: Live > DB] when sources conflict
        
        CONFIDENCE GUIDELINES:
        - High (0.8-1.0): Multiple sources align, real-time data available, no contradictions
        - Medium (0.5-0.7): Some contradictions resolved, fallback data used
        - Low (0.2-0.4): Multiple contradictions, limited data, high uncertainty
        
        Your analysis should be data-driven, specific, investment-decision ready, and include clear reasoning for confidence levels."""
        
        try:
            llm_response = await self.llm_manager.generate(
                prompt=prompt,
                system_prompt=system_prompt
            )
            
            # Enhanced JSON parsing with fallbacks
            try:
                parsed_response = json.loads(llm_response)
                
                # Validate required fields
                required_fields = ['headline', 'body', 'key_points', 'risk_score']
                for field in required_fields:
                    if field not in parsed_response:
                        logger.warning(f"Missing required field: {field}")
                        parsed_response[field] = self._get_default_value(field, base_context)
                
                # Add attribution summary if missing
                if 'attribution_summary' not in parsed_response:
                    parsed_response['attribution_summary'] = self._generate_attribution_summary(attribution, dynamic_context)
                
                return parsed_response
                
            except json.JSONDecodeError as e:
                logger.error(f"JSON parsing failed: {e}")
                # Fallback: Extract key information from text response
                return self._parse_text_response(llm_response, base_context)
                
        except Exception as e:
            logger.error(f"Enhanced LLM generation failed: {e}")
            return self._create_fallback_response(base_context, str(e))
    
    def _build_enhanced_fusion_prompt(self, base_context: Dict, dynamic_context: Dict,
                                     merged_insights: Dict, attribution: Dict) -> str:
        """Build comprehensive prompt with detailed attribution and contradiction info"""
        
        ticker = base_context.get('ticker', 'UNKNOWN')
        query = base_context.get('query', '')
        
        prompt = f"""COMPREHENSIVE FINANCIAL ANALYSIS REQUEST

Asset: {ticker}
User Query: "{query}"
Analysis Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}

=== DATABASE INSIGHTS (Historical Context) ===
Modules Executed: {', '.join(base_context.get('modules_executed', []))}
Base Confidence: {base_context.get('base_confidence', 0):.2f}
Evidence Quality: {base_context.get('evidence_summary', {}).get('evidence_quality', 'unknown')}

Database Findings:"""
        
        # Add detailed DB insights
        db_insights = base_context.get('db_insights', {})
        for module, result in db_insights.items():
            if isinstance(result, dict):
                confidence = result.get('confidence', 0.5)
                if module == 'risk':
                    prompt += f"\n- Risk Assessment [Confidence: {confidence:.2f}]: {result.get('answer', 'N/A')[:150]}..."
                elif module == 'options':
                    prompt += f"\n- Options Flow [Confidence: {confidence:.2f}]: {result.get('insight', 'N/A')[:150]}..."
                elif module == 'move_explainer':
                    prompt += f"\n- Movement Analysis [Confidence: {confidence:.2f}]: {result.get('summary', 'N/A')[:150]}..."
                elif module == 'macro_gap':
                    prompt += f"\n- Gap Forecast [Confidence: {confidence:.2f}]: {result.get('gap_prediction', 'N/A')[:150]}..."
        
        prompt += f"""

=== LIVE MARKET INTELLIGENCE ===
Tools Executed: {', '.join(dynamic_context.get('tools_executed', []))}
Tools Confidence: {dynamic_context.get('tools_confidence', 0):.2f}
Fallback Used: {', '.join(dynamic_context.get('fallback_used', [])) or 'None'}

Real-Time Data:"""
        
        # Add detailed live data with rankings
        live_market = dynamic_context.get('live_market', {})
        if live_market:
            market_ranking = dynamic_context.get('evidence_ranking', {}).get('market_data', {})
            reliability = market_ranking.get('reliability', 0.5)
            prompt += f"\n- Market Data [Reliability: {reliability:.2f}]:"
            prompt += f"\n  • Price: {live_market.get('current_price', 'N/A')} ({live_market.get('change_pct', 0):+.2f}%)"
            prompt += f"\n  • Volume: {live_market.get('volume', 'N/A')}, State: {live_market.get('market_state', 'N/A')}"
        
        live_news = dynamic_context.get('live_news', {})
        if live_news and 'news' in dynamic_context.get('tools_executed', []):
            news_ranking = dynamic_context.get('evidence_ranking', {}).get('news', {})
            signal_strength = news_ranking.get('signal_strength', 0.5)
            prompt += f"\n- News Intelligence [Signal: {signal_strength:.2f}]:"
            prompt += f"\n  • Sentiment: {live_news.get('sentiment_score', 0.5):.2f}"
            prompt += f"\n  • Articles: {live_news.get('total_articles', 0)}"
            headlines = live_news.get('headlines', [])
            if headlines:
                prompt += f"\n  • Latest: {headlines[0].get('headline', 'N/A')[:100]}..."
        
        live_options = dynamic_context.get('live_options', {})
        if live_options and 'options' in dynamic_context.get('tools_executed', []):
            prompt += f"\n- Options Flow:"
            prompt += f"\n  • Unusual Activity: {live_options.get('unusual_activity', False)}"
            prompt += f"\n  • Call/Put Ratio: {live_options.get('call_put_ratio', 1.0):.2f}"
            prompt += f"\n  • IV Percentile: {live_options.get('iv_percentile', 0.5):.2f}"
        
        prompt += f"""

=== ATTRIBUTION WEIGHTS (Your Analysis Priority) ===
Market Data: {attribution.get('market', 0)*100:.0f}%
News: {attribution.get('news', 0)*100:.0f}%
Social: {attribution.get('social', 0)*100:.0f}%
Macro: {attribution.get('macro', 0)*100:.0f}%

=== CONTRADICTIONS & CONSENSUS ===
Consensus Points: {merged_insights.get('consensus_points', [])}
Contradictions Detected: {merged_insights.get('contradictions', [])}
Resolution Strategy: {merged_insights.get('resolution_strategy', '')}
Confidence Impact: {merged_insights.get('confidence_impact', 1.0):.2f}

ANALYSIS REQUIREMENTS:
1. Synthesize ALL available information using attribution weights
2. Address contradictions explicitly - prefer real-time when conflicts arise
3. Include confidence levels for each major claim
4. Provide specific, actionable insights for the user query
5. Use proper attribution format for every data point
6. Calculate risk score based on all evidence and contradictions
7. Ensure response is investment-decision ready

RESPOND IN VALID JSON FORMAT ONLY."""
        
        return prompt
    
    def _generate_attribution_summary(self, attribution: Dict, dynamic_context: Dict) -> str:
        """Generate attribution summary based on sources"""
        summary_parts = []
        
        # Market data
        if attribution.get('market', 0) > 0.3:
            source = dynamic_context.get('live_market', {}).get('source', 'unknown')
            summary_parts.append(f"Market data ({source}): {attribution.get('market', 0)*100:.0f}%")
        
        # News
        if attribution.get('news', 0) > 0.2:
            articles = dynamic_context.get('live_news', {}).get('total_articles', 0)
            summary_parts.append(f"News ({articles} articles): {attribution.get('news', 0)*100:.0f}%")
        
        # Include fallback notice
        fallback_used = dynamic_context.get('fallback_used', [])
        if fallback_used:
            summary_parts.append(f"Fallback used for: {', '.join(fallback_used)}")
        
        return "; ".join(summary_parts) if summary_parts else "Analysis based on available database and live sources"
    
    def _get_default_value(self, field: str, base_context: Dict) -> Any:
        """Get default values for missing fields"""
        defaults = {
            'headline': f"Analysis for {base_context.get('ticker', 'Asset')}",
            'body': "Analysis completed with available data sources.",
            'key_points': ["Analysis completed", "Review data sources"],
            'risk_score': 0.5
        }
        return defaults.get(field, '')
    
    def _parse_text_response(self, text_response: str, base_context: Dict) -> Dict[str, Any]:
        """Parse non-JSON text response as fallback"""
        return {
            'headline': f"Analysis for {base_context.get('ticker', 'Asset')}",
            'body': text_response[:500] + "..." if len(text_response) > 500 else text_response,
            'key_points': ['Analysis completed from available sources', 'Review detailed analysis'],
            'risk_score': 0.5,
            'attribution_summary': 'Text response parsing used'
        }
    
    def _create_fallback_response(self, base_context: Dict, error_msg: str) -> Dict[str, Any]:
        """Create fallback response when LLM fails"""
        return {
            'headline': f"Analysis Error for {base_context.get('ticker', 'Asset')}",
            'body': f"Unable to generate complete analysis: {error_msg}. Please review individual module results.",
            'key_points': ['Technical error occurred', 'Review database insights', 'Check tool connectivity'],
            'risk_score': 0.5,
            'attribution_summary': f'Error: {error_msg}'
        }
    
    def _calculate_overall_confidence_enhanced(self, base_context: Dict, dynamic_context: Dict,
                                              attribution: Dict) -> float:
        """Calculate enhanced overall confidence with evidence ranking and contradictions"""
        
        base_confidence = base_context.get('base_confidence', 0.0)
        tools_confidence = dynamic_context.get('tools_confidence', 0.0)
        evidence_ranking = dynamic_context.get('evidence_ranking', {})
        contradictions_count = len(dynamic_context.get('contradictions_detected', []))
        fallback_count = len(dynamic_context.get('fallback_used', []))
        
        # Base weighted confidence
        db_weight = 0.6 if base_context.get('modules_executed') else 0.0
        tools_weight = 0.4 if dynamic_context.get('tools_executed') else 0.0
        
        if db_weight + tools_weight > 0:
            base_overall = (
                (base_confidence * db_weight + tools_confidence * tools_weight) / 
                (db_weight + tools_weight)
            )
        else:
            base_overall = 0.0
        
        # Evidence quality boost
        evidence_boost = 0.0
        for tool, ranking in evidence_ranking.items():
            overall_score = ranking.get('overall_score', 0.5)
            evidence_boost += (overall_score - 0.5) * 0.1  # ±0.05 per tool
        
        # Contradiction penalty
        contradiction_penalty = min(contradictions_count * 0.1, 0.3)  # Max 30% penalty
        
        # Fallback penalty
        fallback_penalty = min(fallback_count * 0.05, 0.15)  # Max 15% penalty
        
        # Calculate final confidence
        final_confidence = base_overall + evidence_boost - contradiction_penalty - fallback_penalty
        
        return min(max(final_confidence, 0.0), 1.0)
    
    def _detect_contradictions(self, base_context: Dict, dynamic_context: Dict) -> List[str]:
        """Enhanced contradiction detection between DB and live data"""
        contradictions = []
        
        # Include tool-level contradictions
        tool_contradictions = dynamic_context.get('contradictions_detected', [])
        contradictions.extend(tool_contradictions)
        
        # DB vs Live sentiment contradiction
        db_sentiment = self._extract_sentiment_from_db(base_context.get('db_insights', {}))
        live_sentiment = dynamic_context.get('live_news', {}).get('sentiment_score', 0.5)
        
        if abs(db_sentiment - live_sentiment) > 0.3:
            contradictions.append(
                f"Historical sentiment ({db_sentiment:.2f}) contradicts current news sentiment ({live_sentiment:.2f})"
            )
        
        # Volume vs Price movement contradiction
        live_market = dynamic_context.get('live_market', {})
        price_change = live_market.get('change_pct', 0)
        volume = live_market.get('volume', 0)
        
        if abs(price_change) > 3.0 and volume < 500000:  # Large move, low volume
            contradictions.append(f"Large price move ({price_change:.1f}%) on low volume ({volume:,})")
        
        return contradictions
    
    def _extract_sentiment_from_db(self, db_insights: Dict) -> float:
        """Extract overall sentiment from DB insights"""
        confidences = []
        
        for module, result in db_insights.items():
            if isinstance(result, dict):
                conf = result.get('confidence', 0.5)
                confidences.append(conf)
        
        return sum(confidences) / len(confidences) if confidences else 0.5
    
    def _create_visuals_payload_enhanced(self, base_context: Dict, dynamic_context: Dict) -> Dict[str, Any]:
        """Create enhanced payload for frontend visualizations"""
        
        live_market = dynamic_context.get('live_market', {})
        live_news = dynamic_context.get('live_news', {})
        live_options = dynamic_context.get('live_options', {})
        evidence_ranking = dynamic_context.get('evidence_ranking', {})
        
        return {
            'candles': {
                'current_price': live_market.get('current_price'),
                'change_pct': live_market.get('change_pct'),
                'day_high': live_market.get('day_high'),
                'day_low': live_market.get('day_low'),
                'reliability': evidence_ranking.get('market_data', {}).get('reliability', 0.5)
            },
            'volume': {
                'current': live_market.get('volume'),
                'unusual_activity': live_options.get('unusual_activity', False),
                'signal_strength': evidence_ranking.get('options', {}).get('signal_strength', 0.5)
            },
            'sentiment': {
                'news_score': live_news.get('sentiment_score', 0.5),
                'social_score': dynamic_context.get('live_social', {}).get('sentiment_score', 0.5),
                'db_sentiment': self._extract_sentiment_from_db(base_context.get('db_insights', {})),
                'sentiment_clarity': evidence_ranking.get('news', {}).get('sentiment_clarity', 0.5)
            },
            'risk': {
                'overall_score': base_context.get('base_confidence', 0.5),
                'factors': self._extract_risk_factors(base_context),
                'contradictions_count': len(dynamic_context.get('contradictions_detected', []))
            },
            'options_heatmap': {
                **live_options,
                'evidence_ranking': evidence_ranking.get('options', {})
            },
            'macro_timeseries': dynamic_context.get('live_macro', {}),
            'evidence_quality': {
                'total_tools': len(dynamic_context.get('tools_executed', [])),
                'fallback_used': dynamic_context.get('fallback_used', []),
                'overall_ranking': {k: v.get('overall_score', 0.5) for k, v in evidence_ranking.items()}
            }
        }
    
    def _extract_risk_factors(self, base_context: Dict) -> List[str]:
        """Extract risk factors from base context"""
        risk_factors = []
        
        db_insights = base_context.get('db_insights', {})
        risk_data = db_insights.get('risk', {})
        
        if risk_data:
            answer = risk_data.get('answer', '').lower()
            # Enhanced risk factor extraction
            risk_keywords = {
                'Market volatility': ['volatility', 'volatile', 'swing', 'fluctuation'],
                'Competitive pressure': ['competition', 'competitor', 'market share'],
                'Regulatory risks': ['regulation', 'regulatory', 'compliance', 'fda', 'sec'],
                'Liquidity concerns': ['liquidity', 'volume', 'trading'],
                'Economic sensitivity': ['economic', 'recession', 'gdp', 'inflation'],
                'Technical risks': ['technical', 'support', 'resistance', 'trend']
            }
            
            for factor, keywords in risk_keywords.items():
                if any(keyword in answer for keyword in keywords):
                    risk_factors.append(factor)
        
        return risk_factors
    
    def _summarize_db_context(self, base_context: Dict) -> str:
        """Create enhanced summary of database context"""
        modules = base_context.get('modules_executed', [])
        confidence = base_context.get('base_confidence', 0.0)
        evidence_summary = base_context.get('evidence_summary', {})
        evidence_count = evidence_summary.get('total_evidence_chunks', 0)
        confidence_range = evidence_summary.get('confidence_range', [0, 0])
        
        return f"Analyzed using {len(modules)} modules ({', '.join(modules)}) with {evidence_count} evidence chunks. Confidence: {confidence:.2f} (range: {confidence_range[0]:.2f}-{confidence_range[1]:.2f})"
    
    def _extract_db_evidence(self, base_context: Dict) -> List[Dict]:
        """Extract evidence list from database context"""
        all_evidence = []
        
        db_insights = base_context.get('db_insights', {})
        for module, result in db_insights.items():
            if isinstance(result, dict) and 'evidence' in result:
                evidence = result['evidence']
                if isinstance(evidence, list):
                    # Add module source to each evidence
                    for item in evidence:
                        if isinstance(item, dict):
                            item['module_source'] = module
                    all_evidence.extend(evidence)
        
        return all_evidence
    
    def _create_error_response(self, error_msg: str) -> Dict[str, Any]:
        """Create enhanced error response structure"""
        return {
            'answer': {
                'headline': 'Analysis Error',
                'body': f'Unable to complete analysis: {error_msg}',
                'key_points': ['Technical error occurred during fusion', 'Review individual module results'],
                'risk_score': 0.5,
                'attribution_summary': f'Error during fusion: {error_msg}'
            },
            'db_context': {'summary': 'Error', 'evidence': [], 'modules_executed': []},
            'live_tools': {
                'market': {}, 'news': {}, 'social': {}, 'options': {}, 'macro': {},
                'evidence_ranking': {}, 'tools_activated': {}
            },
            'fusion': {
                'attribution': {}, 'confidence': 0.0, 'contradictions': [], 
                'consensus_points': [], 'resolution_strategy': 'Error', 'fallback_used': []
            },
            'visuals_payload': {},
            'timestamp': datetime.now().isoformat(),
            'error': error_msg
        }
