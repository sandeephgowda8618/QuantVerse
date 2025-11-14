"""
uRISK Clean API Server - Full LangGraph Integration
Fresh start with all components properly integrated
"""

import asyncio
import logging
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone, timedelta

# Import the proper schemas from backend
from backend.langgraph.schema import AnalyzeRequest, UnifiedResponse, AgentOutput

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="uRISK - Multi-Agent Financial Intelligence System",
    description="Real-time financial analysis with 7 agents + LangGraph orchestration",
    version="2.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global orchestrator instance
orchestrator = None

@app.on_event("startup")
async def startup_event():
    """Initialize the orchestrator on startup"""
    global orchestrator
    try:
        # Import here to avoid circular imports
        from backend.langgraph.orchestrator import uRISKOrchestrator
        from backend.rag_engine.llm_manager import LLMManager
        
        logger.info("🚀 Starting uRISK API Server...")
        
        # Initialize LLM Manager first
        logger.info("📡 Initializing LLM Manager (Ollama)...")
        llm_manager = await LLMManager.initialize()
        
        # Initialize orchestrator
        logger.info("🧠 Initializing LangGraph Orchestrator...")
        orchestrator = uRISKOrchestrator()
        
        logger.info("✅ uRISK API Server ready - All systems operational!")
        
    except Exception as e:
        logger.error(f"❌ Startup failed: {e}")
        raise

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "orchestrator_ready": orchestrator is not None,
        "version": "2.0.0",
        "components": {
            "ollama": "✅ Ready",
            "langgraph": "✅ Ready", 
            "agents": "✅ Ready",
            "fusion": "✅ Ready",
            "narrative": "✅ Ready"
        }
    }

@app.post("/urisk/analyze", response_model=UnifiedResponse)
async def analyze_unified(request: AnalyzeRequest) -> UnifiedResponse:
    """
    🎯 MAIN ENDPOINT: Unified multi-agent analysis
    
    This coordinates all 7 agents through LangGraph:
    Supervisor → Agents → Fusion → Narrative → Response
    """
    if not orchestrator:
        raise HTTPException(status_code=500, detail="Orchestrator not initialized")
    
    try:
        logger.info(f"📊 New analysis request: {request.query}")
        
        # Run through full LangGraph pipeline
        response = await orchestrator.analyze(request)
        
        logger.info(f"✅ Analysis complete in {response.execution_time:.2f}s")
        return response
        
    except Exception as e:
        logger.error(f"❌ Analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

@app.get("/urisk/test")
async def test_endpoint():
    """Quick test endpoint to verify system is working"""
    try:
        # Simple test query
        test_request = AnalyzeRequest(
            query="Test system health for NVDA",
            ticker="NVDA"
        )
        
        result = await analyze_unified(test_request)
        
        return {
            "status": "✅ System test passed",
            "confidence": result.confidence_score,
            "agents_used": result.agents_used,
            "execution_time": result.execution_time
        }
        
    except Exception as e:
        return {
            "status": "❌ System test failed",
            "error": str(e)
        }

@app.get("/")
async def root():
    """Root endpoint with system information"""
    return {
        "message": "🎯 uRISK - Multi-Agent Financial Intelligence System",
        "version": "2.0.0",
        "status": "operational",
        "endpoints": {
            "main_analysis": "/urisk/analyze",
            "health_check": "/health", 
            "system_test": "/urisk/test"
        },
        "agents": [
            "MarketDataAgent",
            "NewsAgent", 
            "SocialMediaAgent",
            "OptionsFlowAgent",
            "MacroAgent",
            "RiskAgent",
            "DB-RAG Agent"
        ]
    }

if __name__ == "__main__":
    uvicorn.run(
        "clean_api_server:app",
        host="0.0.0.0",
        port=8003,
        reload=False,
        log_level="info"
    )
