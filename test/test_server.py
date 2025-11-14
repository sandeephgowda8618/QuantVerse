"""
Test server for uRISK agents without database dependencies
"""

import logging
from fastapi import FastAPI
from fastapi.responses import JSONResponse

# Import only the essential components without DB dependencies
from backend.agents.unified_agent import AgentFactory
from backend.langgraph.orchestrator import uRISKOrchestrator
from backend.langgraph.schema import AnalyzeRequest, UnifiedResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create simplified FastAPI app
app = FastAPI(
    title="uRISK Test API",
    description="Test API for agent functionality without DB",
    version="1.0.0"
)

# Initialize orchestrator
orchestrator = uRISKOrchestrator()

@app.get("/", tags=["Health"])
async def root():
    return {"status": "healthy", "service": "uRISK Test API", "version": "1.0.0"}

@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "components": {
            "agents": "ready",
            "orchestrator": "ready"
        }
    }

@app.post("/urisk/analyze", response_model=UnifiedResponse)
async def unified_analyze(request: AnalyzeRequest) -> UnifiedResponse:
    """Main orchestrator endpoint for testing"""
    try:
        logger.info(f"Processing request: {request.query}")
        response = await orchestrator.analyze(request)
        return response
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        return UnifiedResponse(
            natural_language={
                "headline": f"Analysis failed: {str(e)}",
                "summary": "System error occurred",
                "key_points": []
            },
            structured={"error": str(e)},
            metadata={"error": True}
        )

@app.get("/test/agents")
async def test_agents():
    """Test all available agents"""
    results = {}
    
    for agent_name in AgentFactory.get_available_agents():
        try:
            agent = AgentFactory.create_agent(agent_name)
            result = await agent.run("AAPL", "test query")
            results[agent_name] = {
                "status": "success",
                "confidence": result.confidence,
                "key_finding": result.key_finding
            }
        except Exception as e:
            results[agent_name] = {
                "status": "error",
                "error": str(e)
            }
    
    return results

if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting uRISK Test Server on port 8001...")
    uvicorn.run("test_server:app", host="0.0.0.0", port=8001, reload=False)
