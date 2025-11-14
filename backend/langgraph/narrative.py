"""
LangGraph Narrative Node - Final LLM response generation
Uses Ollama/Llama 3.1 for natural language synthesis
"""

import logging
import json
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from .schema import OrchestratorState

logger = logging.getLogger(__name__)

class NarrativeNode:
    """
    Final stage: LLM-powered narrative generation
    Takes structured agent outputs and creates natural language response
    """
    
    def __init__(self, llm_manager=None):
        self.llm_manager = llm_manager
        
        # Response templates
        self.templates = {
            'headline': "{primary_finding} (Confidence: {confidence:.0%})",
            'attribution_summary': "Analysis based on: {sources}",
            'contradiction_warning': "⚠️ Mixed signals detected: {contradictions}"
        }

    async def run(self, state: OrchestratorState) -> OrchestratorState:
        """
        Generate final natural language response
        """
        try:
            # Ensure LLM is available
            if not self.llm_manager:
                await self._initialize_llm()
            
            if not self.llm_manager:
                # Fallback to template-based response
                state.final_answer = self._generate_template_response(state)
            else:
                # Use LLM for sophisticated response
                state.final_answer = await self._generate_llm_response(state)
            
            logger.info("Narrative generation complete")
            return state
            
        except Exception as e:
            logger.error(f"Narrative generation error: {e}")
            state.final_answer = self._generate_fallback_response(state, str(e))
            return state

    async def _initialize_llm(self):
        """Initialize LLM manager if available"""
        try:
            from ..rag_engine.llm_manager import LLMManager
            self.llm_manager = await LLMManager.initialize()
            logger.info("LLM Manager initialized for narrative generation")
        except Exception as e:
            logger.warning(f"Could not initialize LLM Manager: {e}")
            self.llm_manager = None

    async def _generate_llm_response(self, state: OrchestratorState) -> Dict[str, Any]:
        """Generate response using LLM"""
        try:
            # Prepare structured input for LLM
            llm_input = self._prepare_llm_input(state)
            
            # Create prompt
            system_prompt = """You are a professional quantitative analyst specializing in financial markets. 
            Given structured evidence from multiple data sources, provide a clear and concise explanation.
            
            Your response must be valid JSON with this exact structure:
            {
                "headline": "Brief 1-line summary",
                "body": "2-3 paragraph detailed explanation",
                "bullets": ["Key point 1", "Key point 2", "Key point 3"],
                "risk_assessment": "Brief risk summary",
                "confidence_explanation": "Why this confidence level"
            }
            
            Do not invent data. Base everything on the provided evidence. Include source attribution."""
            
            prompt = f"""Analyze this structured market evidence and provide explanation:

QUERY: {state.query_text}
SYMBOL: {state.symbol}
TIME WINDOW: {state.start_ts} to {state.end_ts}

AGENT EVIDENCE:
{json.dumps(llm_input, indent=2)}

ATTRIBUTION: {state.attribution}
CONTRADICTIONS: {state.contradictions}
OVERALL CONFIDENCE: {state.overall_confidence:.2f}

Provide professional analysis in the required JSON format."""

            # Get LLM response
            if self.llm_manager and hasattr(self.llm_manager, 'generate'):
                llm_response = await self.llm_manager.generate(
                    prompt=prompt,
                    system_prompt=system_prompt
                )
            else:
                raise Exception("LLM manager not available")
            
            # Parse and clean response
            parsed_response = self._clean_and_parse_llm_response(llm_response)
            
            # Structure final response
            return {
                "natural_language": {
                    "headline": parsed_response.get("headline", "Analysis complete"),
                    "body": parsed_response.get("body", ""),
                    "bullets": parsed_response.get("bullets", []),
                    "risk_assessment": parsed_response.get("risk_assessment", ""),
                    "confidence_explanation": parsed_response.get("confidence_explanation", "")
                },
                "structured": {
                    "agents": state.agent_outputs,
                    "attribution": state.attribution,
                    "contradictions": state.contradictions,
                    "overall_confidence": state.overall_confidence,
                    "fusion_summary": state.fusion_summary
                },
                "metadata": {
                    "query": state.query_text,
                    "symbol": state.symbol,
                    "time_window": {
                        "start": state.start_ts.isoformat() if state.start_ts else None,
                        "end": state.end_ts.isoformat() if state.end_ts else None
                    },
                    "agents_used": state.agents_to_run,
                    "generated_at": datetime.now(timezone.utc).isoformat()
                }
            }
            
        except Exception as e:
            logger.error(f"LLM response generation failed: {e}")
            return self._generate_template_response(state)

    def _prepare_llm_input(self, state: OrchestratorState) -> Dict[str, Any]:
        """Prepare clean input for LLM"""
        llm_input = {
            "agent_findings": [],
            "summary_stats": {
                "total_agents": len(state.agent_outputs),
                "avg_confidence": 0.0,
                "evidence_count": 0
            }
        }
        
        total_confidence = 0.0
        total_evidence = 0
        
        for output in state.agent_outputs:
            agent_summary = {
                "agent": output.get("agent_name", "unknown"),
                "confidence": output.get("confidence", 0.0),
                "finding": output.get("key_finding", ""),
                "evidence_count": len(output.get("evidence", [])),
                "key_metrics": []
            }
            
            # Extract key metrics for LLM context
            for metric in output.get("metrics", [])[:3]:  # Top 3 metrics
                if isinstance(metric, dict) and "name" in metric:
                    agent_summary["key_metrics"].append({
                        "name": metric["name"],
                        "value": metric.get("value"),
                        "unit": metric.get("unit", "")
                    })
            
            llm_input["agent_findings"].append(agent_summary)
            total_confidence += agent_summary["confidence"]
            total_evidence += agent_summary["evidence_count"]
        
        # Calculate summary stats
        if state.agent_outputs:
            llm_input["summary_stats"]["avg_confidence"] = total_confidence / len(state.agent_outputs)
        llm_input["summary_stats"]["evidence_count"] = total_evidence
        
        return llm_input

    def _clean_and_parse_llm_response(self, response: str) -> Dict[str, Any]:
        """Clean and parse LLM response JSON"""
        try:
            # Clean response
            cleaned = response.strip()
            
            # Remove markdown code blocks
            if cleaned.startswith('```json'):
                cleaned = cleaned[7:]
            elif cleaned.startswith('```'):
                cleaned = cleaned[3:]
            
            if cleaned.endswith('```'):
                cleaned = cleaned[:-3]
            
            cleaned = cleaned.strip()
            
            # Find JSON content
            if not cleaned.startswith('{') and '{' in cleaned:
                start_idx = cleaned.find('{')
                end_idx = cleaned.rfind('}')
                if start_idx != -1 and end_idx != -1:
                    cleaned = cleaned[start_idx:end_idx+1]
            
            # Parse JSON
            parsed = json.loads(cleaned)
            
            # Validate required fields
            required_fields = ["headline", "body", "bullets"]
            for field in required_fields:
                if field not in parsed:
                    parsed[field] = f"Missing {field}"
            
            return parsed
            
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            return {
                "headline": "Analysis complete",
                "body": "Response parsing failed. Raw response available in metadata.",
                "bullets": ["LLM response could not be parsed"],
                "risk_assessment": "Unknown",
                "confidence_explanation": "Response parsing error",
                "raw_response": response
            }

    def _generate_template_response(self, state: OrchestratorState) -> Dict[str, Any]:
        """Generate response using templates (fallback)"""
        try:
            # Get primary finding
            primary_finding = "Market analysis complete"
            primary_agent = "system"
            
            if state.agent_outputs:
                # Find highest confidence agent
                best_output = max(state.agent_outputs, key=lambda x: x.get('confidence', 0))
                primary_finding = best_output.get('key_finding', primary_finding)
                primary_agent = best_output.get('agent_name', primary_agent)
            
            # Generate headline
            headline = self.templates['headline'].format(
                primary_finding=primary_finding,
                confidence=state.overall_confidence or 0.0
            )
            
            # Generate body
            body_parts = [f"Analysis of {state.symbol} shows: {primary_finding}"]
            
            if state.attribution:
                top_sources = sorted(state.attribution.items(), key=lambda x: x[1], reverse=True)[:3]
                sources = ", ".join([f"{agent} ({weight:.0%})" for agent, weight in top_sources])
                body_parts.append(f"Primary evidence sources: {sources}")
            
            if state.contradictions:
                body_parts.append(f"Note: {len(state.contradictions)} conflicting signals detected")
            
            body = " ".join(body_parts)
            
            # Generate bullets
            bullets = []
            for output in state.agent_outputs[:5]:  # Top 5 agents
                agent_name = output.get('agent_name', 'unknown')
                finding = output.get('key_finding', '')
                confidence = output.get('confidence', 0.0)
                bullets.append(f"{agent_name}: {finding} (confidence: {confidence:.0%})")
            
            return {
                "natural_language": {
                    "headline": headline,
                    "body": body,
                    "bullets": bullets,
                    "risk_assessment": "Template-based analysis",
                    "confidence_explanation": f"Based on {len(state.agent_outputs)} agent(s)"
                },
                "structured": {
                    "agents": state.agent_outputs,
                    "attribution": state.attribution or {},
                    "contradictions": state.contradictions or [],
                    "overall_confidence": state.overall_confidence or 0.0,
                    "fusion_summary": state.fusion_summary or "Template response"
                },
                "metadata": {
                    "query": state.query_text,
                    "symbol": state.symbol,
                    "response_type": "template",
                    "agents_used": state.agents_to_run,
                    "generated_at": datetime.now(timezone.utc).isoformat()
                }
            }
            
        except Exception as e:
            logger.error(f"Template response generation failed: {e}")
            return self._generate_fallback_response(state, str(e))

    def _generate_fallback_response(self, state: OrchestratorState, error: str) -> Dict[str, Any]:
        """Ultimate fallback response"""
        return {
            "natural_language": {
                "headline": f"Analysis of {state.symbol or 'unknown symbol'} completed with errors",
                "body": f"System encountered an error during analysis: {error}",
                "bullets": ["Analysis failed", "Fallback response generated"],
                "risk_assessment": "Unable to assess",
                "confidence_explanation": "System error"
            },
            "structured": {
                "agents": [],
                "attribution": {},
                "contradictions": [],
                "overall_confidence": 0.0,
                "fusion_summary": "Fallback response due to error"
            },
            "metadata": {
                "query": state.query_text,
                "symbol": state.symbol,
                "response_type": "error_fallback",
                "error": error,
                "generated_at": datetime.now(timezone.utc).isoformat()
            }
        }
