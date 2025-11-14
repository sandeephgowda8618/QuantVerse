#!/usr/bin/env python3
"""
Comprehensive Agent Validation Test
Tests all 4 RAG modules via the 3-stage agent system
Validates real-time data integration and response quality
"""

import asyncio
import json
import logging
from datetime import datetime
import requests
import sys
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Base URL
BASE_URL = "http://localhost:8000"

def test_endpoint_health():
    """Test basic connectivity"""
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code == 200:
            logger.info("✅ FastAPI server is running")
            return True
        else:
            logger.error(f"❌ Health check failed: {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"❌ Cannot connect to server: {e}")
        return False

def test_agent_routing():
    """Test that all 4 modules are accessible via agent"""
    
    test_queries = [
        {
            "name": "Risk Analysis Query",
            "query": "What are the key risk factors for NVDA stock right now?",
            "ticker": "NVDA",
            "expected_modules": ["risk"],
            "mode": "full"
        },
        {
            "name": "Options Flow Query", 
            "query": "Show me unusual options activity in NVDA today",
            "ticker": "NVDA",
            "expected_modules": ["options"],
            "mode": "full"
        },
        {
            "name": "Move Explainer Query",
            "query": "Why did NVDA move so much yesterday?",
            "ticker": "NVDA", 
            "expected_modules": ["move_explainer"],
            "mode": "full"
        },
        {
            "name": "Macro Gap Query",
            "query": "Will NVDA gap up tomorrow after Fed announcement?",
            "ticker": "NVDA",
            "expected_modules": ["macro_gap"],
            "mode": "full"
        },
        {
            "name": "Multi-Module Query",
            "query": "Comprehensive analysis of NVDA risks, options flow, recent moves and gap potential",
            "ticker": "NVDA",
            "expected_modules": ["risk", "options", "move_explainer", "macro_gap"],
            "mode": "full"
        }
    ]
    
    results = {}
    
    for test in test_queries:
        logger.info(f"\n🧪 Testing: {test['name']}")
        logger.info(f"Query: {test['query']}")
        
        try:
            payload = {
                "query": test['query'],
                "ticker": test['ticker'],
                "mode": test['mode']
            }
            
            response = requests.post(
                f"{BASE_URL}/explain/",
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Check if expected modules were executed
                db_context = data.get('db_context', {})
                modules_executed = []
                
                # Extract modules from db_context
                if 'base_insights' in db_context:
                    modules_executed = list(db_context['base_insights'].keys())
                elif 'modules_executed' in db_context:
                    modules_executed = db_context['modules_executed']
                
                # Check pipeline metadata
                pipeline_meta = data.get('pipeline_metadata', {})
                stage_durations = pipeline_meta.get('stage_durations', {})
                
                # Check live tools data
                live_tools = data.get('live_tools', {})
                tools_executed = live_tools.get('tools_executed', []) if live_tools else []
                
                result = {
                    'success': True,
                    'modules_executed': modules_executed,
                    'expected_modules': test['expected_modules'],
                    'modules_match': all(mod in modules_executed for mod in test['expected_modules']),
                    'confidence': data.get('confidence', 0),
                    'has_live_data': bool(tools_executed),
                    'tools_executed': tools_executed,
                    'stage_durations': stage_durations,
                    'response_structure': {
                        'has_answer': 'answer' in data,
                        'has_db_context': 'db_context' in data,
                        'has_live_tools': 'live_tools' in data,
                        'has_fusion': 'fusion' in data,
                        'has_pipeline_meta': 'pipeline_metadata' in data
                    }
                }
                
                # Log results
                logger.info(f"✅ Success: {result['success']}")
                logger.info(f"📊 Modules executed: {modules_executed}")
                logger.info(f"🎯 Expected modules met: {result['modules_match']}")
                logger.info(f"🔗 Live data integrated: {result['has_live_data']}")
                logger.info(f"⚡ Tools executed: {tools_executed}")
                logger.info(f"⏱️  Stage durations: {stage_durations}")
                logger.info(f"📈 Confidence: {result['confidence']:.2f}")
                
            else:
                logger.error(f"❌ Request failed: {response.status_code}")
                logger.error(f"Response: {response.text}")
                result = {
                    'success': False,
                    'error': f"HTTP {response.status_code}: {response.text}",
                    'modules_executed': [],
                    'expected_modules': test['expected_modules'],
                    'modules_match': False
                }
            
        except Exception as e:
            logger.error(f"❌ Test failed: {e}")
            result = {
                'success': False,
                'error': str(e),
                'modules_executed': [],
                'expected_modules': test['expected_modules'],
                'modules_match': False
            }
        
        results[test['name']] = result
        
    return results

def test_individual_modules():
    """Test individual module endpoints for comparison"""
    
    logger.info("\n🔍 Testing individual module endpoints...")
    
    endpoints = [
        {
            "name": "Risk Assessment",
            "url": "/chat",
            "payload": {
                "message": "What are the risk factors for NVDA?",
                "ticker": "NVDA"
            }
        },
        {
            "name": "Options Flow",
            "url": "/options-flow/analyze", 
            "payload": {
                "ticker": "NVDA",
                "user_question": "Show me unusual options activity"
            }
        },
        {
            "name": "Move Explainer",
            "url": "/explain-move/analyze",
            "payload": {
                "ticker": "NVDA"
            }
        },
        {
            "name": "Macro Gap",
            "url": "/macro-gap/predict",
            "payload": {
                "asset": "NVDA",
                "question": "Will NVDA gap tomorrow?"
            }
        }
    ]
    
    results = {}
    
    for endpoint in endpoints:
        logger.info(f"\n📡 Testing {endpoint['name']}")
        
        try:
            response = requests.post(
                f"{BASE_URL}{endpoint['url']}",
                json=endpoint['payload'],
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                
                result = {
                    'success': True,
                    'has_answer': 'answer' in data,
                    'has_evidence': 'evidence' in data,
                    'confidence': data.get('confidence', 0),
                    'response_size': len(str(data))
                }
                
                logger.info(f"✅ {endpoint['name']}: Success")
                logger.info(f"📝 Has answer: {result['has_answer']}")
                logger.info(f"🔍 Has evidence: {result['has_evidence']}")
                logger.info(f"📈 Confidence: {result['confidence']}")
                
            else:
                logger.error(f"❌ {endpoint['name']}: Failed {response.status_code}")
                result = {
                    'success': False,
                    'error': f"HTTP {response.status_code}"
                }
                
        except Exception as e:
            logger.error(f"❌ {endpoint['name']}: Error {e}")
            result = {
                'success': False,
                'error': str(e)
            }
            
        results[endpoint['name']] = result
    
    return results

def generate_report(agent_results, individual_results):
    """Generate comprehensive test report"""
    
    logger.info("\n" + "="*80)
    logger.info("📊 COMPREHENSIVE AGENT VALIDATION REPORT")
    logger.info("="*80)
    
    # Agent system results
    logger.info("\n🤖 AGENT SYSTEM RESULTS:")
    
    total_tests = len(agent_results)
    successful_tests = sum(1 for r in agent_results.values() if r['success'])
    
    logger.info(f"Overall Success Rate: {successful_tests}/{total_tests} ({successful_tests/total_tests*100:.1f}%)")
    
    # Module coverage
    all_expected_modules = set()
    all_executed_modules = set()
    
    for result in agent_results.values():
        all_expected_modules.update(result.get('expected_modules', []))
        all_executed_modules.update(result.get('modules_executed', []))
    
    logger.info(f"Module Coverage: {len(all_executed_modules)}/4 modules accessible via agent")
    logger.info(f"Expected Modules: {sorted(all_expected_modules)}")
    logger.info(f"Executed Modules: {sorted(all_executed_modules)}")
    
    # Real-time data integration
    tests_with_live_data = sum(1 for r in agent_results.values() if r.get('has_live_data', False))
    logger.info(f"Live Data Integration: {tests_with_live_data}/{total_tests} tests received real-time data")
    
    # Individual module comparison
    logger.info("\n🔧 INDIVIDUAL MODULE RESULTS:")
    individual_success = sum(1 for r in individual_results.values() if r['success'])
    logger.info(f"Individual Endpoints: {individual_success}/{len(individual_results)} working")
    
    # Detailed breakdown
    logger.info("\n📋 DETAILED TEST BREAKDOWN:")
    
    for test_name, result in agent_results.items():
        logger.info(f"\n{test_name}:")
        logger.info(f"  ✓ Success: {result['success']}")
        logger.info(f"  📊 Modules: {result.get('modules_executed', [])}")
        logger.info(f"  🎯 Expected Match: {result.get('modules_match', False)}")
        logger.info(f"  🔗 Live Data: {result.get('has_live_data', False)}")
        logger.info(f"  ⚡ Tools: {result.get('tools_executed', [])}")
        logger.info(f"  📈 Confidence: {result.get('confidence', 0):.2f}")
        
        if not result['success']:
            logger.info(f"  ❌ Error: {result.get('error', 'Unknown')}")
    
    # Recommendations
    logger.info("\n💡 RECOMMENDATIONS:")
    
    if successful_tests < total_tests:
        logger.info("- ⚠️  Some agent tests failed - check backend logs for errors")
    
    if len(all_executed_modules) < 4:
        missing = set(['risk', 'options', 'move_explainer', 'macro_gap']) - all_executed_modules
        logger.info(f"- ⚠️  Missing modules in agent: {missing}")
    
    if tests_with_live_data == 0:
        logger.info("- ⚠️  No real-time data detected - Stage 2 (Dynamic Tools) may not be working")
    
    if individual_success < len(individual_results):
        logger.info("- ⚠️  Some individual endpoints failed - check base services")
    
    if successful_tests == total_tests and len(all_executed_modules) == 4 and tests_with_live_data > 0:
        logger.info("- ✅ All systems operational! 3-stage agent pipeline is working correctly.")
    
    logger.info("\n" + "="*80)

def main():
    """Main test execution"""
    
    logger.info("🚀 Starting Comprehensive Agent Validation")
    logger.info(f"Testing against: {BASE_URL}")
    
    # Check server health
    if not test_endpoint_health():
        logger.error("❌ Server not accessible. Start the FastAPI server first.")
        sys.exit(1)
    
    # Test agent routing and functionality
    logger.info("\n🤖 Testing 3-Stage Agent System...")
    agent_results = test_agent_routing()
    
    # Test individual modules for comparison
    individual_results = test_individual_modules()
    
    # Generate comprehensive report
    generate_report(agent_results, individual_results)
    
    # Save results to file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = f"agent_validation_report_{timestamp}.json"
    
    full_report = {
        'timestamp': datetime.now().isoformat(),
        'agent_results': agent_results,
        'individual_results': individual_results,
        'summary': {
            'agent_success_rate': sum(1 for r in agent_results.values() if r['success']) / len(agent_results),
            'individual_success_rate': sum(1 for r in individual_results.values() if r['success']) / len(individual_results),
            'modules_accessible': list(set().union(*[r.get('modules_executed', []) for r in agent_results.values()])),
            'live_data_integration': sum(1 for r in agent_results.values() if r.get('has_live_data', False)) > 0
        }
    }
    
    with open(report_file, 'w') as f:
        json.dump(full_report, f, indent=2)
    
    logger.info(f"📄 Detailed report saved to: {report_file}")

if __name__ == "__main__":
    main()
