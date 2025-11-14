#!/usr/bin/env python3
"""
Final System Verification - Tests all components
"""

import asyncio
import sys
import os
import json
import requests
import time
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.abspath('.'))

async def test_agents_directly():
    """Test agents directly without server"""
    print("🔧 Testing Agents Directly (No Server Required)")
    print("=" * 60)
    
    try:
        from backend.agents.unified_agent import AgentFactory
        from backend.agents.db_rag_agent import DBRAGAgent
        
        # Test DB-RAG Agent specifically
        print("\n1️⃣ Testing DB-RAG Agent Integration...")
        db_rag = DBRAGAgent()
        
        print(f"   RAG Pipelines Available: {list(db_rag.rag_pipelines.keys())}")
        
        result = await db_rag.run("NVDA", "risk analysis for semiconductor stocks", None, None)
        print(f"   ✅ DB-RAG Response: Confidence {result.confidence}")
        print(f"   📊 Evidence Count: {len(result.evidence) if result.evidence else 0}")
        print(f"   📈 Metrics Count: {len(result.metrics) if result.metrics else 0}")
        
        # Test all 7 agents
        print("\n2️⃣ Testing All 7 Unified Agents...")
        agents = AgentFactory.get_available_agents()
        results = {}
        
        for agent_name in agents:
            try:
                agent = AgentFactory.create_agent(agent_name)
                result = await agent.run("AAPL", f"analyze {agent_name} factors", None, None)
                results[agent_name] = {
                    "confidence": result.confidence,
                    "status": "✅ SUCCESS"
                }
                print(f"   ✅ {agent_name}: {result.confidence:.2f}")
            except Exception as e:
                results[agent_name] = {
                    "confidence": 0.0,
                    "status": f"❌ ERROR: {str(e)[:50]}"
                }
                print(f"   ❌ {agent_name}: {str(e)[:50]}")
        
        return results
        
    except Exception as e:
        print(f"❌ Direct agent test failed: {e}")
        return {}

def test_server_endpoints():
    """Test server endpoints"""
    print("\n🌐 Testing Server Endpoints")
    print("=" * 60)
    
    base_url = "http://localhost:8001"
    
    # Test health endpoint
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        if response.status_code == 200:
            print("   ✅ Health endpoint working")
        else:
            print(f"   ❌ Health endpoint returned {response.status_code}")
            return False
    except Exception as e:
        print(f"   ❌ Cannot connect to server: {e}")
        return False
    
    # Test main orchestrator endpoint
    try:
        payload = {
            "query": "explain TSLA price movement with multiple sources",
            "ticker": "TSLA"
        }
        response = requests.post(
            f"{base_url}/urisk/analyze", 
            json=payload, 
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            confidence = data.get('structured', {}).get('overall_confidence', 0)
            agents_count = len(data.get('structured', {}).get('agents', []))
            processing_time = data.get('metadata', {}).get('processing_time_seconds', 0)
            
            print(f"   ✅ Main orchestrator working")
            print(f"   📊 Overall confidence: {confidence:.2f}")
            print(f"   🤖 Agents executed: {agents_count}")
            print(f"   ⏱️ Processing time: {processing_time:.2f}s")
            
            # Show agent breakdown
            for agent in data.get('structured', {}).get('agents', []):
                agent_name = agent.get('agent_name', 'unknown')
                agent_conf = agent.get('confidence', 0)
                print(f"      • {agent_name}: {agent_conf:.2f}")
            
            return True
        else:
            print(f"   ❌ Orchestrator returned {response.status_code}: {response.text[:100]}")
            return False
            
    except Exception as e:
        print(f"   ❌ Orchestrator test failed: {e}")
        return False

def test_data_providers():
    """Test data provider accessibility"""
    print("\n📊 Testing Data Provider Access")
    print("=" * 60)
    
    try:
        from backend.data_providers.news_aggregator import NewsAggregator
        from backend.data_providers.market_router import MarketDataRouter
        from datetime import datetime, timezone, timedelta
        
        # Test news aggregator
        news_agg = NewsAggregator()
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(hours=24)
        
        news_articles = asyncio.run(news_agg.get_company_news("AAPL", start_time, end_time))
        print(f"   ✅ News Aggregator: {len(news_articles)} articles retrieved")
        
        # Test market router
        market_router = MarketDataRouter()
        # Test if market router can be instantiated
        print(f"   ✅ Market Router: Initialized successfully")
        print(f"      • Primary provider: {getattr(market_router, 'primary_provider_name', 'mock')}")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Data provider test failed: {e}")
        return False

def generate_final_report(agent_results, server_working, data_providers_working):
    """Generate comprehensive system status report"""
    print("\n" + "="*80)
    print("🎯 FINAL SYSTEM VERIFICATION REPORT")
    print("="*80)
    
    # Agent status
    working_agents = [name for name, result in agent_results.items() if "SUCCESS" in result.get("status", "")]
    agent_success_rate = len(working_agents) / len(agent_results) if agent_results else 0
    
    print(f"🤖 AGENT SYSTEM STATUS:")
    print(f"   • Success Rate: {agent_success_rate:.1%} ({len(working_agents)}/{len(agent_results)})")
    print(f"   • Working Agents: {', '.join(working_agents) if working_agents else 'None'}")
    
    # Server status
    print(f"🌐 SERVER STATUS:")
    print(f"   • API Server: {'✅ WORKING' if server_working else '❌ NOT WORKING'}")
    print(f"   • Main Orchestrator: {'✅ WORKING' if server_working else '❌ NOT WORKING'}")
    
    # Data provider status
    print(f"📊 DATA PROVIDERS:")
    print(f"   • Provider Access: {'✅ WORKING' if data_providers_working else '❌ LIMITED'}")
    
    # Overall system status
    overall_score = (agent_success_rate + (1 if server_working else 0) + (1 if data_providers_working else 0)) / 3
    
    print(f"\n🎯 OVERALL SYSTEM HEALTH: {overall_score:.1%}")
    
    if overall_score >= 0.8:
        status_emoji = "🟢"
        status_text = "EXCELLENT - Production Ready"
    elif overall_score >= 0.6:
        status_emoji = "🟡" 
        status_text = "GOOD - Minor Issues"
    else:
        status_emoji = "🔴"
        status_text = "NEEDS ATTENTION"
    
    print(f"{status_emoji} STATUS: {status_text}")
    
    # Recommendations
    print(f"\n💡 RECOMMENDATIONS:")
    if agent_success_rate < 1.0:
        print("   • Fix failing agents for full functionality")
    if not server_working:
        print("   • Start the backend server for API access")
    if not data_providers_working:
        print("   • Configure external data provider APIs")
    
    if overall_score >= 0.8:
        print("   • System is ready for CLI usage!")
        print("   • Run: python -m cli.urisk_cli")
    
    print("\n" + "="*80)
    print("✅ VERIFICATION COMPLETE!")
    print("="*80)

async def main():
    """Run comprehensive system verification"""
    print("🚀 uRISK Final System Verification")
    print("Testing all components for production readiness...")
    print()
    
    # Test components
    agent_results = await test_agents_directly()
    server_working = test_server_endpoints()
    data_providers_working = test_data_providers()
    
    # Generate final report
    generate_final_report(agent_results, server_working, data_providers_working)

if __name__ == "__main__":
    asyncio.run(main())
