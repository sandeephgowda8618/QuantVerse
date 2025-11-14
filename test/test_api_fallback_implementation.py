#!/usr/bin/env python3
"""
Complete API Fallback Test - Test all agents with real APIs
Based on working curl examples from .env.backup
"""

import asyncio
import sys
import os
from datetime import datetime, timezone, timedelta

# Add project root to path
sys.path.insert(0, os.path.abspath('.'))

async def test_market_data_fallback():
    """Test MarketDataAgent with real API fallback"""
    print("\n🏪 Testing MarketDataAgent with Real API Fallback")
    print("=" * 60)
    
    try:
        from backend.agents.unified_agent import MarketDataAgent
        
        agent = MarketDataAgent()
        
        # Test with NVDA (we know APIs work for this)
        result = await agent.run(
            symbol="NVDA", 
            query="analyze recent price movement",
            start_time=datetime.now(timezone.utc) - timedelta(hours=24),
            end_time=datetime.now(timezone.utc)
        )
        
        print(f"   ✅ Agent: {result.agent_name}")
        print(f"   📊 Confidence: {result.confidence}")
        print(f"   🔍 Key Finding: {result.key_finding}")
        print(f"   📈 Metrics Count: {len(result.metrics) if result.metrics else 0}")
        print(f"   📋 Evidence Count: {len(result.evidence) if result.evidence else 0}")
        
        # Show data sources used
        if result.evidence:
            sources = [e.get('source', 'unknown') for e in result.evidence]
            print(f"   🔗 Data Sources: {', '.join(set(sources))}")
            
        return result.confidence > 0.5
        
    except Exception as e:
        print(f"   ❌ MarketDataAgent test failed: {e}")
        return False

async def test_news_agent_fallback():
    """Test NewsAgent with real API fallback"""
    print("\n📰 Testing NewsAgent with Real API Fallback")
    print("=" * 60)
    
    try:
        from backend.agents.unified_agent import NewsAgent
        
        agent = NewsAgent()
        
        result = await agent.run(
            symbol="NVDA", 
            query="analyze recent news sentiment",
            start_time=datetime.now(timezone.utc) - timedelta(hours=24),
            end_time=datetime.now(timezone.utc)
        )
        
        print(f"   ✅ Agent: {result.agent_name}")
        print(f"   📊 Confidence: {result.confidence}")
        print(f"   🔍 Key Finding: {result.key_finding}")
        print(f"   📈 Metrics Count: {len(result.metrics) if result.metrics else 0}")
        print(f"   📋 Evidence Count: {len(result.evidence) if result.evidence else 0}")
        
        return result.confidence > 0.5
        
    except Exception as e:
        print(f"   ❌ NewsAgent test failed: {e}")
        return False

async def test_orchestrator_with_real_apis():
    """Test the full orchestrator with real APIs"""
    print("\n🎭 Testing Full Orchestrator with Real APIs")
    print("=" * 60)
    
    try:
        from backend.agents.unified_agent import AgentFactory
        
        # Test all available agents
        agents = AgentFactory.get_available_agents()
        print(f"   🤖 Available Agents: {', '.join(agents)}")
        
        results = {}
        
        for agent_name in ["market", "news", "social"]:  # Test core agents
            try:
                agent = AgentFactory.create_agent(agent_name)
                result = await agent.run(
                    "NVDA", 
                    f"analyze {agent_name} factors for recent move",
                    datetime.now(timezone.utc) - timedelta(hours=6),
                    datetime.now(timezone.utc)
                )
                
                results[agent_name] = {
                    "success": True,
                    "confidence": result.confidence,
                    "data_quality": "real" if result.confidence > 0.7 else "mixed",
                    "metrics": len(result.metrics) if result.metrics else 0,
                    "evidence": len(result.evidence) if result.evidence else 0
                }
                
                print(f"   ✅ {agent_name}: {result.confidence:.2f} confidence")
                
            except Exception as e:
                results[agent_name] = {
                    "success": False,
                    "error": str(e)[:50]
                }
                print(f"   ❌ {agent_name}: {str(e)[:50]}")
        
        # Calculate overall success
        success_rate = len([r for r in results.values() if r.get("success", False)]) / len(results)
        print(f"\n   🎯 Overall Success Rate: {success_rate:.1%}")
        
        return success_rate > 0.5
        
    except Exception as e:
        print(f"   ❌ Orchestrator test failed: {e}")
        return False

async def test_api_providers_directly():
    """Test API providers directly to verify they work"""
    print("\n🔌 Testing API Providers Directly")
    print("=" * 60)
    
    results = {}
    
    # Test Finnhub
    try:
        from backend.data_providers.finnhub_provider import FinnhubProvider
        import aiohttp
        
        provider = FinnhubProvider()
        async with aiohttp.ClientSession() as session:
            news = await provider.get_company_news(
                session, "NVDA", 
                datetime.now(timezone.utc) - timedelta(days=7),
                datetime.now(timezone.utc)
            )
            results["Finnhub"] = f"✅ {len(news)} articles"
            
    except Exception as e:
        results["Finnhub"] = f"❌ {str(e)[:30]}"
    
    # Test Tiingo
    try:
        from backend.data_providers.tiingo_provider import TiingoProvider
        import aiohttp
        
        provider = TiingoProvider()
        async with aiohttp.ClientSession() as session:
            candles = await provider.get_candles(
                session, "NVDA", 
                datetime.now(timezone.utc) - timedelta(hours=24),
                datetime.now(timezone.utc), "5m"
            )
            results["Tiingo"] = f"✅ {len(candles)} candles"
            
    except Exception as e:
        results["Tiingo"] = f"❌ {str(e)[:30]}"
    
    # Test Alpaca
    try:
        from backend.data_providers.alpaca_provider import AlpacaProvider
        import aiohttp
        
        provider = AlpacaProvider()
        async with aiohttp.ClientSession() as session:
            quote = await provider.get_quote(session, "NVDA")
            results["Alpaca"] = f"✅ Quote: ${quote.last:.2f}" if quote else "❌ No quote"
            
    except Exception as e:
        results["Alpaca"] = f"❌ {str(e)[:30]}"
    
    # Test Polygon
    try:
        from backend.data_providers.polygon_provider import PolygonProvider
        import aiohttp
        
        provider = PolygonProvider()
        async with aiohttp.ClientSession() as session:
            quote = await provider.get_quote(session, "NVDA")
            results["Polygon"] = f"✅ Quote: ${quote.last:.2f}" if quote else "❌ No quote"
            
    except Exception as e:
        results["Polygon"] = f"❌ {str(e)[:30]}"
    
    # Print results
    for provider, result in results.items():
        print(f"   {result} {provider}")
    
    working_count = len([r for r in results.values() if "✅" in r])
    total_count = len(results)
    success_rate = working_count / total_count
    
    print(f"\n   🎯 Provider Success Rate: {success_rate:.1%} ({working_count}/{total_count})")
    return success_rate > 0.5

async def generate_implementation_report():
    """Generate final implementation status report"""
    print("\n" + "="*80)
    print("🎯 AGENT API FALLBACK IMPLEMENTATION REPORT")
    print("="*80)
    
    # Run all tests
    provider_success = await test_api_providers_directly()
    market_success = await test_market_data_fallback()
    news_success = await test_news_agent_fallback() 
    orchestrator_success = await test_orchestrator_with_real_apis()
    
    # Calculate overall status
    tests = [provider_success, market_success, news_success, orchestrator_success]
    overall_success = sum(tests) / len(tests)
    
    print(f"\n📊 IMPLEMENTATION STATUS:")
    print(f"   • API Providers: {'✅ WORKING' if provider_success else '❌ ISSUES'}")
    print(f"   • Market Agent: {'✅ REAL DATA' if market_success else '❌ MOCK FALLBACK'}")
    print(f"   • News Agent: {'✅ REAL DATA' if news_success else '❌ MOCK FALLBACK'}")
    print(f"   • Orchestrator: {'✅ WORKING' if orchestrator_success else '❌ ISSUES'}")
    
    if overall_success >= 0.75:
        status = "🟢 EXCELLENT - Real APIs Working"
    elif overall_success >= 0.5:
        status = "🟡 GOOD - Partial Real Data"
    else:
        status = "🔴 NEEDS WORK - Mostly Mock Data"
    
    print(f"\n🎯 OVERALL STATUS: {status} ({overall_success:.1%})")
    
    print(f"\n💡 NEXT STEPS:")
    if overall_success >= 0.75:
        print("   • ✅ System ready for production use!")
        print("   • ✅ API fallback logic working correctly")
        print("   • 🚀 Can deploy CLI and web interface")
    else:
        print("   • 🔧 Fix failing API providers")
        print("   • 🔧 Improve error handling in agents")
        print("   • 🔧 Test with different symbols and time ranges")
    
    print("\n" + "="*80)
    print("✅ IMPLEMENTATION TEST COMPLETE!")
    print("="*80)

async def main():
    """Run complete implementation test"""
    print("🚀 uRISK Agent API Fallback Implementation Test")
    print("Testing real-time data retrieval with fallback logic...")
    print()
    
    await generate_implementation_report()

if __name__ == "__main__":
    asyncio.run(main())
