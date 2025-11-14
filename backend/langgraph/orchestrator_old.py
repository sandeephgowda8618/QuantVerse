"""
uRISK Main Orchestrator - Unified Analysis Endpoint
Integrates all agents through LangGraph for comprehensive financial analysis
"""

import logging
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .supervisor import SupervisorNode, AgentExecutor, OrchestratorState, AgentOutput

logger = logging.getLogger(__name__)

class AnalyzeRequest(BaseModel):
    """Request model for unified analysis"""
    query: str = Field(..., description="Natural language query")
    symbol: Optional[str] = Field(None, description="Asset symbol (optional if in query)")
    mode: Optional[str] = Field("auto", description="Analysis mode: auto, risk, options, move, macro")
    user_id: Optional[str] = Field("api_user", description="User identifier")

class AnalyzeResponse(BaseModel):
    """Unified response model"""
    natural_language: Dict[str, Any] = Field(..., description="Human readable analysis")
    structured: Dict[str, Any] = Field(..., description="Machine readable data")
    metadata: Dict[str, Any] = Field(..., description="Processing metadata")

class uRISKOrchestrator:
    """
    Main orchestrator class that coordinates all uRISK agents
    """
    
    def __init__(self):
        self.supervisor = SupervisorNode()
        self.agent_executor = AgentExecutor()
        
        # Import fusion layer for final response generation
        try:
            from ..agents.fusion_layer import FusionLayer
            self.fusion_layer = FusionLayer()
        except Exception as e:
            logger.error(f"Failed to import fusion layer: {e}")
            self.fusion_layer = None
        
        logger.info("uRISK Orchestrator initialized")
    
    async def analyze(self, request: AnalyzeRequest) -> AnalyzeResponse:
        """
        Main unified analysis method
        Coordinates: Supervisor → Agents → Fusion → Response
        """
        start_time = datetime.now(timezone.utc)
        
        try:
            # Create initial state
            state = OrchestratorState(
                query_text=request.query,
                symbol=request.symbol or ""
            )
            
            logger.info(f"Starting analysis for query: {request.query}")
            
            # Stage 1: Supervisor routing
            state = await self.supervisor.route_query(state)
            
            # Stage 2: Agent execution  
            state = await self.agent_executor.execute_agents(state)
            
            # Stage 3: Fusion (if fusion layer available)
            if self.fusion_layer and state.agent_outputs:
                fusion_result = await self._execute_fusion(state)
            else:
                fusion_result = self._create_basic_fusion(state)
            
            # Build final response
            response = self._build_response(state, fusion_result, start_time)
            
            logger.info(f"Analysis completed in {(datetime.now(timezone.utc) - start_time).total_seconds():.2f}s")
            
            return response
            
        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            return self._create_error_response(str(e), start_time)
    
    async def _execute_fusion(self, state: OrchestratorState) -> Dict[str, Any]:
        """Execute fusion layer with agent outputs"""
        
        try:
            # Create fusion context
            fusion_context = {
                'agents': state.agent_outputs,
                'attribution': self._calculate_attribution(state.agent_outputs),
                'contradictions': self._detect_contradictions(state.agent_outputs),
                'confidence_scores': [agent.get('confidence', 0) for agent in state.agent_outputs]
            }
            
            return fusion_context
            
        except Exception as e:
            logger.error(f"Fusion execution failed: {e}")
            return self._create_basic_fusion(state)
    
    def _calculate_attribution(self, agent_outputs: List[Dict[str, Any]]) -> Dict[str, float]:
        """Calculate how much each agent contributed to the analysis"""
        if not agent_outputs:
            return {}
        
        # Weight by confidence
        total_confidence = sum(agent.get('confidence', 0) for agent in agent_outputs)
        if total_confidence == 0:
            # Equal weights if no confidence
            weight = 1.0 / len(agent_outputs)
            return {agent.get('agent_name', ''): weight for agent in agent_outputs}
        
        # Proportional to confidence
        attribution = {}
        for agent in agent_outputs:
            agent_name = agent.get('agent_name', '')
            confidence = agent.get('confidence', 0)
            attribution[agent_name] = confidence / total_confidence
        
        return attribution
    
    def _detect_contradictions(self, agent_outputs: List[Dict[str, Any]]) -> List[str]:
        """Detect contradictions between agent outputs"""
        contradictions = []
        
        # Check for obvious contradictions in key findings
        findings = [agent.get('key_finding', '') for agent in agent_outputs]
        
        # Simple contradiction detection (can be enhanced)
        positive_words = ['positive', 'bullish', 'up', 'rising', 'increase']
        negative_words = ['negative', 'bearish', 'down', 'falling', 'decrease']
        
        has_positive = any(any(word in finding.lower() for word in positive_words) for finding in findings)
        has_negative = any(any(word in finding.lower() for word in negative_words) for finding in findings)
        
        if has_positive and has_negative:
            contradictions.append("Mixed signals detected across agents")
        
        return contradictions
    
    def _create_basic_fusion(self, state: OrchestratorState) -> Dict[str, Any]:
        """Create basic fusion when fusion layer is not available"""
        if not state.agent_outputs:
            return {
                'agents': [],
                'attribution': {},
                'contradictions': [],
                'overall_confidence': 0.0,
                'summary': "No agent outputs available"
            }
        
        attribution = self._calculate_attribution(state.agent_outputs)
        contradictions = self._detect_contradictions(state.agent_outputs)
        
        # Calculate overall confidence
        confidences = [agent.get('confidence', 0) for agent in state.agent_outputs]
        overall_confidence = sum(confidences) / len(confidences) if confidences else 0.0
        
        # Create simple summary
        key_findings = [agent.get('key_finding', '') for agent in state.agent_outputs]
        summary = " ".join(key_findings[:3])  # First 3 findings
        
        return {
            'agents': state.agent_outputs,
            'attribution': attribution,
            'contradictions': contradictions,
            'overall_confidence': overall_confidence,
            'summary': summary
        }
    
    def _build_response(self, state: OrchestratorState, fusion_result: Dict[str, Any], start_time: datetime) -> AnalyzeResponse:
        """Build the final API response"""
        
        # Natural language section
        natural_language = {
            'headline': fusion_result.get('summary', 'Analysis complete'),
            'summary': fusion_result.get('summary', ''),
            'key_points': [agent.get('key_finding', '') for agent in fusion_result.get('agents', [])],
            'attribution_text': self._format_attribution_text(fusion_result.get('attribution', {}))
        }
        
        # Structured section
        structured = {
            'agents': fusion_result.get('agents', []),
            'attribution': fusion_result.get('attribution', {}),
            'contradictions': fusion_result.get('contradictions', []),
            'overall_confidence': fusion_result.get('overall_confidence', 0.0),
            'query_analysis': {
                'symbol': state.symbol,
                'agents_selected': state.agents_to_run
            }
        }
        
        # Metadata section
        metadata = {
            'processing_time_seconds': (datetime.now(timezone.utc) - start_time).total_seconds(),
            'timestamp': start_time.isoformat(),
            'agents_executed': len(fusion_result.get('agents', [])),
            'total_evidence_chunks': sum(len(agent.get('evidence', [])) for agent in fusion_result.get('agents', []))
        }
        
        return AnalyzeResponse(
            natural_language=natural_language,
            structured=structured,
            metadata=metadata
        )
    
    def _format_attribution_text(self, attribution: Dict[str, float]) -> str:
        """Format attribution for natural language response"""
        if not attribution:
            return "Analysis based on available data sources"
        
        sorted_attribution = sorted(attribution.items(), key=lambda x: x[1], reverse=True)
        top_sources = sorted_attribution[:3]  # Top 3 sources
        
        formatted = []
        for source, weight in top_sources:
            percentage = int(weight * 100)
            formatted.append(f"{source} ({percentage}%)")
        
        return f"Primary sources: {', '.join(formatted)}"
    
    def _create_error_response(self, error_message: str, start_time: datetime) -> AnalyzeResponse:
        """Create error response"""
        return AnalyzeResponse(
            natural_language={
                'headline': 'Analysis Error',
                'summary': f'Analysis failed: {error_message}',
                'key_points': [],
                'attribution_text': 'Error occurred during processing'
            },
            structured={
                'agents': [],
                'attribution': {},
                'contradictions': [],
                'overall_confidence': 0.0,
                'query_analysis': {'error': error_message}
            },
            metadata={
                'processing_time_seconds': (datetime.now(timezone.utc) - start_time).total_seconds(),
                'timestamp': start_time.isoformat(),
                'agents_executed': 0,
                'total_evidence_chunks': 0,
                'error': True
            }
        )
    
    async def _execute_fusion(self, state: OrchestratorState) -> Dict[str, Any]:
        """Execute fusion layer with agent outputs"""
        
        try:
            # Convert agent outputs to fusion-compatible format
            base_context = self._create_base_context(state)
            dynamic_context = self._create_dynamic_context(state)
            
            # Execute fusion
            fusion_result = await self.fusion_layer.execute_fusion(
                base_context=base_context,
                dynamic_context=dynamic_context
            )
            
            return fusion_result
            
        except Exception as e:
            logger.error(f"Fusion execution failed: {e}")
            return self._create_basic_fusion(state)
    
    def _create_base_context(self, state: OrchestratorState) -> Dict[str, Any]:
        """Create base context from agent outputs for fusion layer"""
        
        db_insights = {}
        modules_executed = []
        evidence_summary = {'total_evidence_chunks': 0, 'confidence_range': [0, 1]}
        
        for agent_output in state.agent_outputs or []:
            if agent_output.agent_name in ['risk', 'options', 'macro', 'db_rag']:
                db_insights[agent_output.agent_name] = {
                    'confidence': agent_output.confidence,
                    'answer': agent_output.key_finding,
                    'evidence': agent_output.evidence or []
                }
                modules_executed.append(agent_output.agent_name)
                
                if agent_output.evidence:
                    evidence_summary['total_evidence_chunks'] += len(agent_output.evidence)
        
        # Calculate overall base confidence
        confidences = [output.confidence for output in (state.agent_outputs or [])]
        base_confidence = sum(confidences) / len(confidences) if confidences else 0.5
        
        return {
            'ticker': state.symbol,
            'query': state.query_text,
            'modules_executed': modules_executed,
            'db_insights': db_insights,
            'base_confidence': base_confidence,
            'evidence_summary': evidence_summary
        }
    
    def _create_dynamic_context(self, state: OrchestratorState) -> Dict[str, Any]:
        """Create dynamic context from agent outputs for fusion layer"""
        
        live_data = {}
        tools_executed = []
        
        for agent_output in state.agent_outputs or []:
            tools_executed.append(agent_output.agent_name)
            
            if agent_output.agent_name == 'market':
                live_data['live_market'] = self._extract_market_data(agent_output)
            elif agent_output.agent_name == 'news':
                live_data['live_news'] = self._extract_news_data(agent_output)
            elif agent_output.agent_name == 'social':
                live_data['live_social'] = self._extract_social_data(agent_output)
            elif agent_output.agent_name == 'options':
                live_data['live_options'] = self._extract_options_data(agent_output)
            elif agent_output.agent_name == 'macro':
                live_data['live_macro'] = self._extract_macro_data(agent_output)
        
        # Calculate tools confidence
        confidences = [output.confidence for output in (state.agent_outputs or [])]
        tools_confidence = sum(confidences) / len(confidences) if confidences else 0.5
        
        return {
            'ticker': state.symbol,
            'query': state.query_text,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'tools_executed': tools_executed,
            'tools_confidence': tools_confidence,
            'tool_activation': {agent: True for agent in tools_executed},
            'evidence_ranking': self._calculate_evidence_ranking(state.agent_outputs or []),
            'contradictions_detected': [],
            'fallback_used': [],
            **live_data
        }
    
    def _extract_market_data(self, agent_output: AgentOutput) -> Dict[str, Any]:
        """Extract market data from agent output"""
        metrics = agent_output.metrics or []
        market_data = {}
        
        for metric in metrics:
            name = metric.get('name', '')
            value = metric.get('value', 0)
            
            if name == 'current_price':
                market_data['current_price'] = value
            elif name == 'change_pct':
                market_data['change_pct'] = value  
            elif name == 'volume':
                market_data['volume'] = value
        
        market_data['source'] = 'unified_agent'
        return market_data
    
    def _extract_news_data(self, agent_output: AgentOutput) -> Dict[str, Any]:
        """Extract news data from agent output"""
        metrics = agent_output.metrics or []
        news_data = {'headlines': [], 'total_articles': 0}
        
        for metric in metrics:
            name = metric.get('name', '')
            value = metric.get('value', 0)
            
            if name == 'sentiment_score':
                news_data['sentiment_score'] = value
            elif name == 'article_count':
                news_data['total_articles'] = value
        
        return news_data
    
    def _extract_social_data(self, agent_output: AgentOutput) -> Dict[str, Any]:
        """Extract social data from agent output"""
        return {
            'sentiment_score': 0.5,  # Default
            'volume': 0,
            'platform': 'reddit'
        }
    
    def _extract_options_data(self, agent_output: AgentOutput) -> Dict[str, Any]:
        """Extract options data from agent output"""
        return {
            'unusual_activity': False,
            'call_put_ratio': 1.0,
            'iv_percentile': 0.5
        }
    
    def _extract_macro_data(self, agent_output: AgentOutput) -> Dict[str, Any]:
        """Extract macro data from agent output"""
        return {
            'events_count': 0,
            'gap_probability': 0.5,
            'direction': 'neutral'
        }
    
    def _calculate_evidence_ranking(self, agent_outputs: List[AgentOutput]) -> Dict[str, Any]:
        """Calculate evidence ranking for agents"""
        ranking = {}
        
        for output in agent_outputs:
            ranking[output.agent_name] = {
                'overall_score': output.confidence,
                'reliability': output.confidence,
                'signal_strength': output.confidence,
                'sentiment_clarity': output.confidence
            }
        
        return ranking
    
    def _create_basic_fusion(self, state: OrchestratorState) -> Dict[str, Any]:
        """Create basic fusion when fusion layer is unavailable"""
        
        agent_outputs = state.agent_outputs or []
        
        # Calculate overall confidence
        confidences = [output.confidence for output in agent_outputs]
        overall_confidence = sum(confidences) / len(confidences) if confidences else 0.5
        
        # Create headline from highest confidence agent
        best_agent = max(agent_outputs, key=lambda x: x.confidence) if agent_outputs else None
        headline = best_agent.key_finding if best_agent else "Analysis completed"
        
        # Create body from all findings
        key_points = [f"{output.agent_name}: {output.key_finding}" for output in agent_outputs]
        
        # Calculate attribution
        attribution = {}
        if agent_outputs:
            total_confidence = sum(confidences)
            for output in agent_outputs:
                attribution[output.agent_name] = output.confidence / total_confidence if total_confidence > 0 else 1.0 / len(agent_outputs)
        
        return {
            'answer': {
                'headline': headline,
                'body': f"Analysis completed using {len(agent_outputs)} agents. " + ". ".join(key_points[:3]),
                'key_points': key_points,
                'risk_score': 0.5,
                'attribution_summary': f"Analysis from {len(agent_outputs)} agents"
            },
            'fusion': {
                'attribution': attribution,
                'confidence': overall_confidence,
                'contradictions': [],
                'consensus_points': [],
                'resolution_strategy': 'Basic fusion'
            }
        }
    
    def _build_response(self, state: OrchestratorState, fusion_result: Dict[str, Any], 
                       start_time: datetime) -> AnalyzeResponse:
        """Build final response from state and fusion result"""
        
        processing_time = (datetime.now(timezone.utc) - start_time).total_seconds()
        
        # Natural language response
        answer = fusion_result.get('answer', {})
        natural_language = {
            'headline': answer.get('headline', 'Analysis Complete'),
            'body': answer.get('body', 'Analysis completed successfully.'),
            'key_points': answer.get('key_points', []),
            'attribution_summary': answer.get('attribution_summary', ''),
            'confidence': fusion_result.get('fusion', {}).get('confidence', 0.5)
        }
        
        # Structured data response
        structured = {
            'agents': [
                {
                    'agent_name': output.agent_name,
                    'confidence': output.confidence,
                    'key_finding': output.key_finding,
                    'metrics': output.metrics or [],
                    'evidence': output.evidence or []
                }
                for output in (state.agent_outputs or [])
            ],
            'attribution': fusion_result.get('fusion', {}).get('attribution', {}),
            'overall_confidence': fusion_result.get('fusion', {}).get('confidence', 0.5),
            'contradictions': fusion_result.get('fusion', {}).get('contradictions', []),
            'agents_selected': state.agents_selected or [],
            'query_analysis': {
                'symbol_extracted': state.symbol,
                'asset_class': state.asset_class,
                'mode': 'unified'
            }
        }
        
        # Metadata
        metadata = {
            'processing_time_seconds': processing_time,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'agents_executed': len(state.agent_outputs or []),
            'fusion_method': 'advanced' if self.fusion_layer else 'basic',
            'version': '1.0'
        }
        
        return AnalyzeResponse(
            natural_language=natural_language,
            structured=structured,
            metadata=metadata
        )
    
    def _create_error_response(self, error_msg: str, start_time: datetime) -> AnalyzeResponse:
        """Create error response"""
        
        processing_time = (datetime.now(timezone.utc) - start_time).total_seconds()
        
        return AnalyzeResponse(
            natural_language={
                'headline': 'Analysis Error',
                'body': f'Unable to complete analysis: {error_msg}',
                'key_points': ['Technical error occurred', 'Please try again'],
                'attribution_summary': 'Error during processing',
                'confidence': 0.0
            },
            structured={
                'agents': [],
                'attribution': {},
                'overall_confidence': 0.0,
                'contradictions': [],
                'error': error_msg
            },
            metadata={
                'processing_time_seconds': processing_time,
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'agents_executed': 0,
                'error': error_msg,
                'version': '1.0'
            }
        )

# Create router for FastAPI integration
router = APIRouter(prefix="/urisk", tags=["uRISK Unified Analysis"])

# Global orchestrator instance
orchestrator = uRISKOrchestrator()

@router.post("/analyze", response_model=AnalyzeResponse)
async def unified_analyze(request: AnalyzeRequest):
    """
    🚀 Unified Financial Analysis Endpoint
    
    Orchestrates all uRISK agents for comprehensive market intelligence:
    - Market data analysis
    - News sentiment analysis  
    - Options flow analysis
    - Risk assessment
    - Macro forecasting
    - Social sentiment
    
    Returns attributed, confidence-scored analysis with contradiction detection.
    """
    return await orchestrator.analyze(request)

@router.get("/health")
async def health_check():
    """Health check for uRISK orchestrator"""
    return {
        'status': 'healthy',
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'agents_available': ['market', 'news', 'social', 'options', 'macro', 'risk', 'db_rag'],
        'version': '1.0'
    }

@router.get("/agents")
async def list_agents():
    """List available agents and their capabilities"""
    return {
        'agents': [
            {
                'name': 'market',
                'description': 'Real-time market data and technical analysis',
                'capabilities': ['price', 'volume', 'volatility', 'liquidity']
            },
            {
                'name': 'news', 
                'description': 'News sentiment and event analysis',
                'capabilities': ['sentiment', 'headlines', 'event_detection']
            },
            {
                'name': 'social',
                'description': 'Social media sentiment analysis', 
                'capabilities': ['reddit', 'twitter', 'sentiment', 'buzz']
            },
            {
                'name': 'options',
                'description': 'Options flow and unusual activity',
                'capabilities': ['flow', 'volume', 'iv', 'gamma']
            },
            {
                'name': 'macro',
                'description': 'Macro events and gap forecasting',
                'capabilities': ['fomc', 'cpi', 'gaps', 'futures']
            },
            {
                'name': 'risk',
                'description': 'Multi-layered risk assessment',
                'capabilities': ['liquidity', 'regulatory', 'counterparty', 'fx']
            },
            {
                'name': 'db_rag',
                'description': 'Historical knowledge and patterns',
                'capabilities': ['patterns', 'education', 'best_practices']
            }
        ],
        'total_agents': 7
    }
