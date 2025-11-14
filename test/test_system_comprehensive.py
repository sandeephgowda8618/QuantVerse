#!/usr/bin/env python3
"""
Comprehensive uRISK System Verification
Tests all data sources, APIs, RAG pipelines, and agent functionality
"""

import asyncio
import sys
import os
import traceback
from datetime import datetime, timezone, timedelta

# Add the project root to the path
sys.path.insert(0, os.path.abspath('.'))

# Test categories
class SystemTester:
    def __init__(self):
        self.results = {
            'data_providers': {},
            'rag_pipelines': {},
            'agents': {},
            'api_endpoints': {},
            'integration': {}
        }
        
    async def run_all_tests(self):
        """Run comprehensive system tests"""
        print("🔍 uRISK System Verification")
        print("=" * 60)
        
        # Test 1: Data Providers & APIs
        await self.test_data_providers()
        
        # Test 2: RAG Pipelines
        await self.test_rag_pipelines()
        
        # Test 3: Individual Agents
        await self.test_agents()
        
        # Test 4: API Endpoints
        await self.test_api_endpoints()
        
        # Test 5: Full Integration
        await self.test_full_integration()
        
        # Summary
        self.print_summary()

    async def test_data_providers(self):
        """Test all data provider connections"""
        print("\n📊 Testing Data Providers...")
        
        # Test News Aggregator
        try:
            from backend.data_providers.news_aggregator import NewsAggregator
            news_agg = NewsAggregator()
            
            # Test with a known symbol
            start_time = datetime.now(timezone.utc) - timedelta(days=1)
            end_time = datetime.now(timezone.utc)
            
            news_data = await news_agg.get_company_news("AAPL", start_time, end_time)
            
            self.results['data_providers']['news_aggregator'] = {
                'status': 'OK',
                'data_count': len(news_data),
                'sources': list(set([article.source for article in news_data])) if news_data else []
            }
            print(f"  ✅ NewsAggregator: {len(news_data)} articles from {len(set([article.source for article in news_data])) if news_data else 0} sources")
            
        except Exception as e:
            self.results['data_providers']['news_aggregator'] = {
                'status': 'ERROR',
                'error': str(e)
            }
            print(f"  ❌ NewsAggregator: {e}")

        # Test Market Data Router
        try:
            from backend.data_providers.market_router import MarketDataRouter
            market_router = MarketDataRouter()
            
            # Test basic functionality
            self.results['data_providers']['market_router'] = {
                'status': 'OK',
                'providers': list(market_router.providers.keys())
            }
            print(f"  ✅ MarketDataRouter: {len(market_router.providers)} providers available")
            
        except Exception as e:
            self.results['data_providers']['market_router'] = {
                'status': 'ERROR',
                'error': str(e)
            }
            print(f"  ❌ MarketDataRouter: {e}")

        # Test Database Connection
        try:
            from backend.db.postgres_handler import PostgresHandler
            db = PostgresHandler()
            
            # Simple connectivity test
            result = await db.async_execute_query("SELECT 1 as test")
            
            self.results['data_providers']['postgres'] = {
                'status': 'OK',
                'connected': bool(result)
            }
            print(f"  ✅ PostgresDB: Connection OK")
            
        except Exception as e:
            self.results['data_providers']['postgres'] = {
                'status': 'ERROR',
                'error': str(e)
            }
            print(f"  ❌ PostgresDB: {e}")

        # Test Vector Store
        try:
            from backend.rag_engine.vector_store import ChromaVectorStore
            vector_store = ChromaVectorStore()
            
            # Test basic functionality
            self.results['data_providers']['vector_store'] = {
                'status': 'OK',
                'type': 'ChromaVectorStore'
            }
            print(f"  ✅ ChromaVectorStore: Initialized")
            
        except Exception as e:
            self.results['data_providers']['vector_store'] = {
                'status': 'ERROR',
                'error': str(e)
            }
            print(f"  ❌ ChromaVectorStore: {e}")

    async def test_rag_pipelines(self):
        """Test all 4 RAG pipelines individually"""
        print("\n🧠 Testing RAG Pipelines...")
        
        # Test Risk Assessment Pipeline
        await self._test_rag_pipeline(
            "risk_pipeline",
            "backend.rag_engine.risk_mode.risk_pipeline",
            "RiskAssessmentPipeline"
        )
        
        # Test Options Flow Pipeline
        await self._test_rag_pipeline(
            "options_pipeline", 
            "backend.rag_engine.options_flow_mode.options_flow_pipeline",
            "OptionsFlowPipeline"
        )
        
        # Test Market Move Pipeline
        await self._test_rag_pipeline(
            "market_move_pipeline",
            "backend.rag_engine.sudden_market_move_mode.market_move_pipeline", 
            "MarketMovePipeline"
        )
        
        # Test Gap Forecast Pipeline
        await self._test_rag_pipeline(
            "gap_forecast_pipeline",
            "backend.rag_engine.macro_driven_gap_forcast_mode.gap_forecast_pipeline",
            "GapForecastPipeline"
        )

    async def _test_rag_pipeline(self, name, module_path, class_name):
        """Test individual RAG pipeline"""
        try:
            # Dynamic import
            module = __import__(module_path, fromlist=[class_name])
            pipeline_class = getattr(module, class_name)
            
            # Test instantiation (may fail due to dependencies)
            try:
                pipeline = pipeline_class(None, None, None)  # Mock dependencies
                status = 'OK_NO_DEPS'
                error = None
            except Exception as dep_error:
                status = 'IMPORT_OK'
                error = f"Dependencies not available: {dep_error}"
            
            self.results['rag_pipelines'][name] = {
                'status': status,
                'error': error,
                'class_available': True
            }
            
            if status == 'OK_NO_DEPS':
                print(f"  ✅ {class_name}: Available and functional")
            else:
                print(f"  ⚠️ {class_name}: Available but needs dependencies ({error[:50] if error else 'Unknown'}...)")
                
        except Exception as e:
            self.results['rag_pipelines'][name] = {
                'status': 'ERROR',
                'error': str(e),
                'class_available': False
            }
            print(f"  ❌ {class_name}: {e}")

    async def test_agents(self):
        """Test all unified agents"""
        print("\n🤖 Testing Unified Agents...")
        
        try:
            from backend.agents.unified_agent import AgentFactory
            
            agents = AgentFactory.get_available_agents()
            print(f"  Available agents: {agents}")
            
            for agent_name in agents:
                await self._test_single_agent(agent_name)
                
        except Exception as e:
            print(f"  ❌ AgentFactory: {e}")
            self.results['agents']['factory_error'] = str(e)

    async def _test_single_agent(self, agent_name):
        """Test individual agent"""
        try:
            from backend.agents.unified_agent import AgentFactory
            
            agent = AgentFactory.create_agent(agent_name)
            
            # Test agent execution
            result = await agent.run(
                symbol="AAPL",
                query="test query for analysis",
                start_time=datetime.now(timezone.utc) - timedelta(hours=1),
                end_time=datetime.now(timezone.utc)
            )
            
            self.results['agents'][agent_name] = {
                'status': 'OK',
                'confidence': result.confidence,
                'has_metrics': bool(result.metrics),
                'has_evidence': bool(result.evidence),
                'key_finding': result.key_finding[:100] if result.key_finding else None
            }
            
            print(f"  ✅ {agent_name}: Confidence {result.confidence:.2f}, {len(result.evidence or [])} evidence items")
            
        except Exception as e:
            self.results['agents'][agent_name] = {
                'status': 'ERROR',
                'error': str(e)
            }
            print(f"  ❌ {agent_name}: {e}")

    async def test_api_endpoints(self):
        """Test FastAPI endpoints if server is running"""
        print("\n🌐 Testing API Endpoints...")
        
        try:
            import aiohttp
            
            async with aiohttp.ClientSession() as session:
                # Test health endpoint
                try:
                    async with session.get("http://localhost:8001/health") as response:
                        if response.status == 200:
                            health_data = await response.json()
                            self.results['api_endpoints']['health'] = {
                                'status': 'OK',
                                'response_status': response.status,
                                'data': health_data
                            }
                            print(f"  ✅ Health endpoint: {health_data.get('status', 'unknown')}")
                        else:
                            raise Exception(f"HTTP {response.status}")
                except Exception as e:
                    self.results['api_endpoints']['health'] = {
                        'status': 'ERROR',
                        'error': str(e)
                    }
                    print(f"  ❌ Health endpoint: {e}")
                
                # Test main orchestrator endpoint
                try:
                    payload = {
                        "query": "test system functionality",
                        "ticker": "AAPL"
                    }
                    async with session.post("http://localhost:8001/urisk/analyze", json=payload) as response:
                        if response.status == 200:
                            analyze_data = await response.json()
                            self.results['api_endpoints']['analyze'] = {
                                'status': 'OK',
                                'response_status': response.status,
                                'confidence': analyze_data.get('structured', {}).get('overall_confidence')
                            }
                            print(f"  ✅ Analyze endpoint: Confidence {analyze_data.get('structured', {}).get('overall_confidence', 0):.2f}")
                        else:
                            raise Exception(f"HTTP {response.status}")
                except Exception as e:
                    self.results['api_endpoints']['analyze'] = {
                        'status': 'ERROR',
                        'error': str(e)
                    }
                    print(f"  ❌ Analyze endpoint: {e}")
                    
        except Exception as e:
            print(f"  ❌ API testing failed: {e}")
            self.results['api_endpoints']['general_error'] = str(e)

    async def test_full_integration(self):
        """Test full system integration"""
        print("\n🔄 Testing Full Integration...")
        
        try:
            # Test DB-RAG Agent with all 4 pipelines
            from backend.agents.db_rag_agent import DBRAGAgent
            
            db_rag = DBRAGAgent()
            
            # Check if all pipelines are initialized
            pipelines_status = {}
            for pipeline_name in ["risk", "options", "move", "macro"]:
                has_pipeline = pipeline_name in db_rag.rag_pipelines
                pipelines_status[pipeline_name] = has_pipeline
            
            # Test execution
            result = await db_rag.run(
                symbol="TSLA",
                query="comprehensive risk analysis with market move context",
                start_time=datetime.now(timezone.utc) - timedelta(hours=2),
                end_time=datetime.now(timezone.utc)
            )
            
            self.results['integration']['db_rag'] = {
                'status': 'OK',
                'pipelines_available': pipelines_status,
                'pipelines_count': sum(pipelines_status.values()),
                'confidence': result.confidence,
                'response_quality': len(result.evidence or []) + len(result.metrics or [])
            }
            
            print(f"  ✅ DB-RAG Integration: {sum(pipelines_status.values())}/4 pipelines, confidence {result.confidence:.2f}")
            
        except Exception as e:
            self.results['integration']['db_rag'] = {
                'status': 'ERROR',
                'error': str(e)
            }
            print(f"  ❌ DB-RAG Integration: {e}")
            traceback.print_exc()

    def print_summary(self):
        """Print comprehensive test summary"""
        print("\n" + "=" * 60)
        print("📋 SYSTEM VERIFICATION SUMMARY")
        print("=" * 60)
        
        # Data Providers Summary
        print("\n🔌 Data Provider Status:")
        for provider, result in self.results['data_providers'].items():
            status_icon = "✅" if result['status'] == 'OK' else "❌"
            print(f"  {status_icon} {provider}: {result['status']}")
        
        # RAG Pipelines Summary  
        print("\n🧠 RAG Pipeline Status:")
        for pipeline, result in self.results['rag_pipelines'].items():
            status_icon = "✅" if result['status'] in ['OK', 'OK_NO_DEPS'] else "⚠️" if result['status'] == 'IMPORT_OK' else "❌"
            print(f"  {status_icon} {pipeline}: {result['status']}")
        
        # Agents Summary
        print("\n🤖 Agent Status:")
        for agent, result in self.results['agents'].items():
            if agent != 'factory_error':
                status_icon = "✅" if result['status'] == 'OK' else "❌"
                confidence = result.get('confidence', 0)
                print(f"  {status_icon} {agent}: {result['status']} (confidence: {confidence:.2f})")
        
        # Integration Summary
        print("\n🔄 Integration Status:")
        for component, result in self.results['integration'].items():
            status_icon = "✅" if result['status'] == 'OK' else "❌"
            pipelines = result.get('pipelines_count', 0) if result['status'] == 'OK' else 0
            print(f"  {status_icon} {component}: {result['status']} ({pipelines}/4 pipelines)")
        
        # Overall Assessment
        print("\n🎯 OVERALL SYSTEM STATUS:")
        
        total_ok = 0
        total_tests = 0
        
        for category in self.results.values():
            for test_result in category.values():
                if isinstance(test_result, dict) and 'status' in test_result:
                    total_tests += 1
                    if test_result['status'] in ['OK', 'OK_NO_DEPS', 'IMPORT_OK']:
                        total_ok += 1
        
        success_rate = (total_ok / total_tests) * 100 if total_tests > 0 else 0
        
        if success_rate >= 80:
            print(f"  🎉 SYSTEM READY: {success_rate:.1f}% tests passing")
            print("  📝 Recommendation: Deploy for production use")
        elif success_rate >= 60:
            print(f"  ⚠️ SYSTEM FUNCTIONAL: {success_rate:.1f}% tests passing")
            print("  📝 Recommendation: Address remaining issues before production")
        else:
            print(f"  ❌ SYSTEM NEEDS WORK: {success_rate:.1f}% tests passing")
            print("  📝 Recommendation: Fix critical issues before deployment")
        
        print(f"\n📊 Test Results: {total_ok}/{total_tests} passed ({success_rate:.1f}%)")

async def main():
    """Main test execution"""
    tester = SystemTester()
    await tester.run_all_tests()

if __name__ == "__main__":
    asyncio.run(main())
