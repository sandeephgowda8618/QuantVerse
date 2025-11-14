"""
Multi-Stage LLM Agent System - Main Orchestrator
Coordinates all 3 stages: DB RAG → Dynamic Tools → Fusion
"""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

from .base_rag_layer import BaseRAGLayer
from .dynamic_tools_layer import DynamicToolsLayer
from .fusion_layer import FusionLayer

logger = logging.getLogger(__name__)

class MultiStageAgent:
    """
    Main orchestrator for the 3-stage LLM pipeline
    Stage 1: DB-powered RAG (BaseContext)
    Stage 2: Dynamic Tools (DynamicContext) 
    Stage 3: Fusion & Final Answer
    """
    
    def __init__(self):
        self.base_rag = BaseRAGLayer()
        self.dynamic_tools = DynamicToolsLayer()
        self.fusion_layer = FusionLayer()
        
        logger.info("MultiStageAgent initialized with 3-stage pipeline")
    
    async def execute_analysis(self, query: str, ticker: str, 
                              timestamp: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Execute complete 3-stage analysis pipeline
        
        Args:
            query: User question/request
            ticker: Stock symbol
            timestamp: Optional timestamp for movement analysis
            
        Returns:
            Complete analysis with attribution and visuals
        """
        try:
            logger.info(f"Starting 3-stage analysis for {ticker}: {query[:100]}...")
            pipeline_start = datetime.now()
            
            # ============================================================
            # STAGE 1: BASE RAG LAYER (DB-Powered Knowledge Retrieval)
            # ============================================================
            logger.info("🚀 STAGE 1: Executing Base RAG Layer...")
            stage1_start = datetime.now()
            
            base_context = await self.base_rag.execute_base_rag(
                query=query,
                ticker=ticker, 
                timestamp=timestamp
            )
            
            stage1_duration = (datetime.now() - stage1_start).total_seconds()
            logger.info(f"✅ STAGE 1 Complete: {stage1_duration:.2f}s - Modules: {base_context.get('modules_executed', [])}")
            
            # ============================================================
            # STAGE 2: DYNAMIC TOOLS LAYER (Real-Time Intelligence)
            # ============================================================
            logger.info("🛠️  STAGE 2: Executing Dynamic Tools Layer...")
            stage2_start = datetime.now()
            
            async with self.dynamic_tools as tools:
                dynamic_context = await tools.execute_dynamic_tools(
                    ticker=ticker,
                    query=query,
                    base_context=base_context
                )
            
            stage2_duration = (datetime.now() - stage2_start).total_seconds()
            logger.info(f"✅ STAGE 2 Complete: {stage2_duration:.2f}s - Tools: {dynamic_context.get('tools_executed', [])}")
            
            # ============================================================
            # STAGE 3: FUSION LAYER (LLM Final Answer)
            # ============================================================
            logger.info("🔮 STAGE 3: Executing Fusion Layer...")
            stage3_start = datetime.now()
            
            final_result = await self.fusion_layer.execute_fusion(
                base_context=base_context,
                dynamic_context=dynamic_context
            )
            
            stage3_duration = (datetime.now() - stage3_start).total_seconds()
            total_duration = (datetime.now() - pipeline_start).total_seconds()
            
            logger.info(f"✅ STAGE 3 Complete: {stage3_duration:.2f}s")
            logger.info(f"🎉 PIPELINE COMPLETE: {total_duration:.2f}s total")
            
            # Add pipeline metadata
            final_result['pipeline_metadata'] = {
                'total_duration': total_duration,
                'stage_durations': {
                    'stage1_base_rag': stage1_duration,
                    'stage2_dynamic_tools': stage2_duration, 
                    'stage3_fusion': stage3_duration
                },
                'query': query,
                'ticker': ticker,
                'timestamp': timestamp.isoformat() if timestamp else None,
                'pipeline_version': '3.0',
                'completed_at': datetime.now().isoformat()
            }
            
            return final_result
            
        except Exception as e:
            logger.error(f"Multi-stage analysis failed: {e}")
            return self._create_pipeline_error_response(query, ticker, str(e))
    
    async def execute_quick_analysis(self, query: str, ticker: str) -> Dict[str, Any]:
        """
        Execute quick analysis (Stage 1 only) for faster responses
        """
        try:
            logger.info(f"Quick analysis for {ticker}: {query[:50]}...")
            
            base_context = await self.base_rag.execute_base_rag(
                query=query,
                ticker=ticker
            )
            
            # Create simplified response
            quick_response = {
                'answer': {
                    'headline': f'Quick Analysis for {ticker}',
                    'body': self._extract_quick_summary(base_context),
                    'key_points': self._extract_key_points(base_context),
                    'risk_score': base_context.get('base_confidence', 0.5)
                },
                'db_context': {
                    'summary': f"DB analysis with {len(base_context.get('modules_executed', []))} modules",
                    'evidence': self._extract_evidence_summary(base_context)
                },
                'mode': 'quick_analysis',
                'confidence': base_context.get('base_confidence', 0.5),
                'timestamp': datetime.now().isoformat()
            }
            
            return quick_response
            
        except Exception as e:
            logger.error(f"Quick analysis failed: {e}")
            return self._create_pipeline_error_response(query, ticker, str(e))
    
    def _extract_quick_summary(self, base_context: Dict) -> str:
        """Extract quick summary from base context"""
        db_insights = base_context.get('db_insights', {})
        
        summaries = []
        
        if 'risk' in db_insights:
            risk_answer = db_insights['risk'].get('answer', '')
            summaries.append(f"Risk Analysis: {risk_answer[:150]}...")
        
        if 'options' in db_insights:
            options_insight = db_insights['options'].get('insight', '')
            summaries.append(f"Options Flow: {options_insight[:150]}...")
        
        if 'move_explainer' in db_insights:
            move_summary = db_insights['move_explainer'].get('summary', '')
            summaries.append(f"Movement: {move_summary[:150]}...")
        
        if 'macro_gap' in db_insights:
            gap_prediction = db_insights['macro_gap'].get('gap_prediction', '')
            summaries.append(f"Gap Forecast: {gap_prediction[:150]}...")
        
        return " | ".join(summaries) if summaries else "Analysis completed with available data."
    
    def _extract_key_points(self, base_context: Dict) -> List[str]:
        """Extract key points from base context"""
        key_points = []
        
        db_insights = base_context.get('db_insights', {})
        
        for module, result in db_insights.items():
            if isinstance(result, dict):
                confidence = result.get('confidence', 0.5)
                if confidence > 0.7:
                    if module == 'risk':
                        key_points.append(f"High-confidence risk assessment completed")
                    elif module == 'options':
                        key_points.append(f"Options flow analysis shows: {result.get('insight', 'activity detected')[:50]}")
                    elif module == 'move_explainer':
                        key_points.append(f"Movement explained: {result.get('summary', 'analysis complete')[:50]}")
                    elif module == 'macro_gap':
                        key_points.append(f"Gap prediction: {result.get('gap_prediction', 'forecast generated')[:50]}")
        
        if not key_points:
            key_points = ["Analysis completed using available database evidence"]
        
        return key_points
    
    def _extract_evidence_summary(self, base_context: Dict) -> List[Dict]:
        """Extract evidence summary for quick response"""
        evidence_summary = []
        
        evidence_info = base_context.get('evidence_summary', {})
        total_chunks = evidence_info.get('total_evidence_chunks', 0)
        confidence_range = evidence_info.get('confidence_range', [0.0, 0.0])
        
        evidence_summary.append({
            'source': 'database_analysis',
            'total_evidence_chunks': total_chunks,
            'confidence_range': confidence_range,
            'modules_executed': base_context.get('modules_executed', [])
        })
        
        return evidence_summary
    
    def _create_pipeline_error_response(self, query: str, ticker: str, error_msg: str) -> Dict[str, Any]:
        """Create standardized error response"""
        return {
            'answer': {
                'headline': 'Analysis Error',
                'body': f'Unable to complete analysis for {ticker}: {error_msg}',
                'key_points': ['Technical error occurred during pipeline execution'],
                'risk_score': 0.5
            },
            'db_context': {
                'summary': 'Pipeline error',
                'evidence': []
            },
            'live_tools': {
                'market': {},
                'news': {},
                'social': {},
                'options': {},
                'macro': {}
            },
            'fusion': {
                'attribution': {},
                'confidence': 0.0,
                'contradictions': [],
                'consensus_points': []
            },
            'visuals_payload': {},
            'pipeline_metadata': {
                'total_duration': 0.0,
                'query': query,
                'ticker': ticker,
                'error': error_msg,
                'pipeline_version': '3.0',
                'completed_at': datetime.now().isoformat()
            },
            'timestamp': datetime.now().isoformat(),
            'error': error_msg
        }

# Singleton instance for global access
_multi_stage_agent_instance = None

def get_multi_stage_agent() -> MultiStageAgent:
    """Get singleton instance of MultiStageAgent"""
    global _multi_stage_agent_instance
    if _multi_stage_agent_instance is None:
        _multi_stage_agent_instance = MultiStageAgent()
    return _multi_stage_agent_instance
