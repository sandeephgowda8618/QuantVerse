#!/usr/bin/env python3
"""
Test script for the unified agent system
Tests the integration of all 7 agents including the real DB-RAG agent
"""

import asyncio
import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.abspath('.'))

from backend.agents.unified_agent import AgentFactory
from backend.langgraph.orchestrator import uRISKOrchestrator
from backend.langgraph.schema import AnalyzeRequest
from datetime import datetime, timezone

async def test_individual_agents():
    """Test each agent individually"""
    print("🧪 Testing Individual Agents...")
    
    agents = AgentFactory.get_available_agents()
    print(f"Available agents: {agents}")
    
    for agent_name in agents:
        try:
            print(f"\n🤖 Testing {agent_name} agent...")
            agent = AgentFactory.create_agent(agent_name)
            
            result = await agent.run(
                symbol="AAPL",
                query="analyze recent price movement and risk factors",
                start_time=datetime.now(timezone.utc),
                end_time=datetime.now(timezone.utc)
            )
            
            print(f"✅ {agent_name} agent:")
            print(f"   Confidence: {result.confidence}")
            print(f"   Key Finding: {result.key_finding}")
            print(f"   Evidence count: {len(result.evidence) if result.evidence else 0}")
            print(f"   Metrics count: {len(result.metrics) if result.metrics else 0}")
            
        except Exception as e:
            print(f"❌ {agent_name} agent failed: {e}")

async def test_orchestrator():
    """Test the full orchestrator with multiple agents"""
    print("\n\n🎯 Testing uRISK Orchestrator...")
    
    try:
        orchestrator = uRISKOrchestrator()
        
        request = AnalyzeRequest(
            query="explain why TSLA dropped 3% today with news and options context",
            ticker="TSLA"
        )
        
        print(f"Query: {request.query}")
        print("Executing orchestrator...")
        
        response = await orchestrator.analyze(request)
        
        print("\n📊 Orchestrator Results:")
        print(f"Natural Language Summary: {response.natural_language.get('headline', 'N/A')}")
        print(f"Overall Confidence: {response.structured.get('overall_confidence', 0)}")
        print(f"Agents Executed: {len(response.structured.get('agents', []))}")
        
        # Show agent breakdown
        for agent in response.structured.get('agents', []):
            print(f"  - {agent.get('agent_name', 'Unknown')}: {agent.get('confidence', 0):.2f} confidence")
        
        # Show attribution
        attribution = response.structured.get('attribution', {})
        if attribution:
            print("\n📈 Attribution:")
            for source, weight in attribution.items():
                print(f"  - {source}: {weight:.2%}")
        
        # Show contradictions if any
        contradictions = response.structured.get('contradictions', [])
        if contradictions:
            print("\n⚠️ Contradictions detected:")
            for contradiction in contradictions:
                print(f"  - {contradiction}")
        
        print(f"\n⏱️ Processing time: {response.metadata.get('processing_time_seconds', 0):.2f}s")
        
    except Exception as e:
        print(f"❌ Orchestrator test failed: {e}")
        import traceback
        traceback.print_exc()

async def test_db_rag_integration():
    """Specifically test the DB-RAG agent integration"""
    print("\n\n🗄️ Testing DB-RAG Integration...")
    
    try:
        db_rag_agent = AgentFactory.create_agent('db_rag')
        
        result = await db_rag_agent.run(
            symbol="NVDA",
            query="risk assessment for semiconductor stocks during market volatility",
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc)
        )
        
        print("✅ DB-RAG Agent Results:")
        print(f"   Agent: {result.agent_name}")
        print(f"   Confidence: {result.confidence}")
        print(f"   Key Finding: {result.key_finding}")
        
        if result.evidence:
            print(f"   Evidence sources: {len(result.evidence)}")
            for i, evidence in enumerate(result.evidence[:2]):  # Show first 2
                print(f"     {i+1}. {evidence.get('source', 'Unknown')}: {evidence.get('snippet', 'N/A')[:100]}...")
        
        if result.metrics:
            print(f"   Metrics: {len(result.metrics)}")
            for metric in result.metrics[:3]:  # Show first 3
                print(f"     - {metric.get('name', 'Unknown')}: {metric.get('value', 'N/A')}")
        
    except Exception as e:
        print(f"❌ DB-RAG test failed: {e}")
        import traceback
        traceback.print_exc()

async def main():
    """Main test runner"""
    print("🚀 uRISK Unified Agent System Test")
    print("=" * 50)
    
    await test_individual_agents()
    await test_orchestrator()
    await test_db_rag_integration()
    
    print("\n" + "=" * 50)
    print("✅ Test suite completed!")

if __name__ == "__main__":
    asyncio.run(main())
