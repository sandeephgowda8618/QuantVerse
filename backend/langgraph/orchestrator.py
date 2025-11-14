"""
uRISK Main Orchestrator - Unified Analysis Endpoint
Integrates all agents through LangGraph for comprehensive financial analysis
"""

import logging
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter

from .supervisor import SupervisorNode, AgentExecutor
from .schema import OrchestratorState, AnalyzeRequest, UnifiedResponse
from ..rag_engine.llm_manager import LLMManager

logger = logging.getLogger(__name__)

class uRISKOrchestrator:
    """
    Main orchestrator class that coordinates all uRISK agents
    """
    
    def __init__(self):
        self.supervisor = SupervisorNode()
        self.agent_executor = AgentExecutor()
        self.llm_manager = None  # Will be initialized asynchronously
        
        logger.info("uRISK Orchestrator initialized")
    
    async def analyze(self, request: AnalyzeRequest) -> UnifiedResponse:
        """
        Main unified analysis method
        Coordinates: Supervisor → Agents → Fusion → Response
        """
        start_time = datetime.now(timezone.utc)
        
        try:
            # Create initial state with proper time window
            current_time = datetime.now(timezone.utc)
            
            state = OrchestratorState(
                query_text=request.query,
                symbol=request.ticker or "",
                start_ts=current_time - timedelta(hours=24),  # Default 24h lookback
                end_ts=current_time,
                user_id=getattr(request, 'user_id', 'api_user'),
                session_id=getattr(request, 'session_id', None)
            )
            
            logger.info(f"Starting analysis for query: {request.query}")
            
            # Stage 1: Supervisor routing
            state = await self.supervisor.route_query(state)
            
            # Stage 2: Agent execution  
            state = await self.agent_executor.execute_agents(state)
            
            # Stage 3: Fusion
            fusion_result = self._create_fusion(state)
            
            # Build final response
            response = self._build_response(state, fusion_result, start_time)
            
            logger.info(f"Analysis completed in {(datetime.now(timezone.utc) - start_time).total_seconds():.2f}s")
            
            return response
            
        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            return self._create_error_response(str(e), start_time)
    
    def _create_fusion(self, state: OrchestratorState) -> Dict[str, Any]:
        """Create fusion results from agent outputs"""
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
        
        # Create summary from key findings
        key_findings = [agent.get('key_finding', '') for agent in state.agent_outputs if agent.get('key_finding')]
        summary = ". ".join(key_findings[:3]) if key_findings else "Analysis complete"
        
        return {
            'agents': state.agent_outputs,
            'attribution': attribution,
            'contradictions': contradictions,
            'overall_confidence': overall_confidence,
            'summary': summary
        }
    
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
        
        # Simple contradiction detection
        positive_words = ['positive', 'bullish', 'up', 'rising', 'increase', 'strong', 'good']
        negative_words = ['negative', 'bearish', 'down', 'falling', 'decrease', 'weak', 'bad']
        
        has_positive = any(any(word in finding.lower() for word in positive_words) for finding in findings)
        has_negative = any(any(word in finding.lower() for word in negative_words) for finding in findings)
        
        if has_positive and has_negative:
            contradictions.append("Mixed signals detected across different data sources")
        
        # Check confidence divergence
        confidences = [agent.get('confidence', 0) for agent in agent_outputs]
        if confidences and (max(confidences) - min(confidences)) > 0.4:
            contradictions.append("Significant confidence variation between sources")
        
        return contradictions
    
    def _build_response(self, state: OrchestratorState, fusion_result: Dict[str, Any], start_time: datetime) -> UnifiedResponse:
        """Build the final API response"""
        
        # Natural language section
        natural_language = {
            'headline': fusion_result.get('summary', 'Analysis complete'),
            'summary': fusion_result.get('summary', ''),
            'key_points': [agent.get('key_finding', '') for agent in fusion_result.get('agents', [])],
            'attribution_text': self._format_attribution_text(fusion_result.get('attribution', {})),
            'confidence_assessment': self._format_confidence_assessment(fusion_result.get('overall_confidence', 0))
        }
        
        # Add contradictions to summary if any
        contradictions = fusion_result.get('contradictions', [])
        if contradictions:
            natural_language['contradictions'] = contradictions
            natural_language['summary'] += f" Note: {'; '.join(contradictions)}"
        
        # Structured section
        structured = {
            'agents': fusion_result.get('agents', []),
            'attribution': fusion_result.get('attribution', {}),
            'contradictions': contradictions,
            'overall_confidence': fusion_result.get('overall_confidence', 0.0),
            'query_analysis': {
                'symbol': state.symbol,
                'agents_selected': state.agents_to_run,
                'query_text': state.query_text
            },
            'agent_summary': {
                agent.get('agent_name', ''): {
                    'confidence': agent.get('confidence', 0),
                    'key_finding': agent.get('key_finding', ''),
                    'evidence_count': len(agent.get('evidence', []))
                } for agent in fusion_result.get('agents', [])
            }
        }
        
        # Metadata section
        metadata = {
            'processing_time_seconds': (datetime.now(timezone.utc) - start_time).total_seconds(),
            'timestamp': start_time.isoformat(),
            'agents_executed': len(fusion_result.get('agents', [])),
            'total_evidence_chunks': sum(len(agent.get('evidence', [])) for agent in fusion_result.get('agents', [])),
            'version': '1.0.0'
        }
        
        return UnifiedResponse(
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
    
    def _format_confidence_assessment(self, confidence: float) -> str:
        """Format confidence score as text"""
        if confidence >= 0.8:
            return "High confidence"
        elif confidence >= 0.6:
            return "Moderate confidence"
        elif confidence >= 0.4:
            return "Low confidence"
        else:
            return "Very low confidence"
    
    def _create_error_response(self, error_message: str, start_time: datetime) -> UnifiedResponse:
        """Create error response"""
        return UnifiedResponse(
            natural_language={
                'headline': 'Analysis Error',
                'summary': f'Analysis failed: {error_message}',
                'key_points': [],
                'attribution_text': 'Error occurred during processing',
                'confidence_assessment': 'N/A'
            },
            structured={
                'agents': [],
                'attribution': {},
                'contradictions': [],
                'overall_confidence': 0.0,
                'query_analysis': {'error': error_message},
                'agent_summary': {}
            },
            metadata={
                'processing_time_seconds': (datetime.now(timezone.utc) - start_time).total_seconds(),
                'timestamp': start_time.isoformat(),
                'agents_executed': 0,
                'total_evidence_chunks': 0,
                'error': True,
                'version': '1.0.0'
            }
        )


# FastAPI Router for orchestrator endpoints
orchestrator_router = APIRouter(prefix="/urisk", tags=["uRISK Analysis"])

# Global orchestrator instance
orchestrator = uRISKOrchestrator()

@orchestrator_router.post("/analyze", response_model=UnifiedResponse)
async def analyze_unified(request: AnalyzeRequest) -> UnifiedResponse:
    """
    Unified analysis endpoint that coordinates all uRISK agents
    """
    return await orchestrator.analyze(request)

@orchestrator_router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "orchestrator": "active",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
