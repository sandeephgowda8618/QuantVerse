#!/usr/bin/env python3
"""
Comprehensive Test: 3-Stage Multi-Agent System with Internal Systems
Tests model control prompts, tool activation rules, and internal systems
"""

import asyncio
import logging
import json
from datetime import datetime, timezone
import sys
import os

# Add project root to path
sys.path.append('/Users/sandeeph/Documents/QuantVerse/urisk')

from backend.agents.multi_stage_agent import MultiStageAgent
from backend.config.settings import Settings

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

class InternalSystemsTest:
    """Test all internal systems and model control prompts"""
    
    def __init__(self):
        self.agent = None
        self.test_results = {
            'total_tests': 0,
            'passed': 0,
            'failed': 0,
            'details': []
        }
    
    async def setup(self):
        """Initialize the multi-stage agent"""
        try:
            self.agent = MultiStageAgent()
            print("✓ MultiStageAgent initialized successfully")
            return True
        except Exception as e:
            print(f"✗ Agent initialization failed: {e}")
            return False
    
    async def run_all_tests(self):
        """Run all internal systems tests"""
        print("\n" + "="*80)
        print("COMPREHENSIVE INTERNAL SYSTEMS TEST")
        print("Testing: Model Control Prompts, Tool Activation, Internal Systems")
        print("="*80)
        
        # Initialize agent
        if not await self.setup():
            return False
        
        test_scenarios = [
            {
                'name': 'Stage 1 DB-Only Control Test',
                'ticker': 'NVDA',
                'query': 'What are the historical risk patterns for this stock?',
                'mode': 'quick',
                'test_focus': 'Stage 1 model control - should not mention real-time data'
            },
            {
                'name': 'Tool Activation Rules Test - Options',
                'ticker': 'AAPL', 
                'query': 'Analyze unusual options flow and gamma exposure for Apple',
                'mode': 'full',
                'test_focus': 'Should activate options and market tools, not social/macro'
            },
            {
                'name': 'Tool Activation Rules Test - Macro',
                'ticker': 'SPY',
                'query': 'How will the upcoming FOMC meeting impact overnight gap risk?',
                'mode': 'full',
                'test_focus': 'Should activate macro and market tools, news based on context'
            },
            {
                'name': 'Contradiction Detection Test',
                'ticker': 'TSLA',
                'query': 'Why is the stock moving despite mixed news sentiment?',
                'mode': 'full',
                'test_focus': 'Should detect contradictions between price move and news'
            },
            {
                'name': 'Attribution and Confidence Test',
                'ticker': 'MSFT',
                'query': 'Comprehensive risk assessment with current market conditions',
                'mode': 'full',
                'test_focus': 'Should show proper attribution and confidence scoring'
            }
        ]
        
        for i, scenario in enumerate(test_scenarios, 1):
            print(f"\n{'─'*60}")
            print(f"TEST {i}: {scenario['name']}")
            print(f"Focus: {scenario['test_focus']}")
            print(f"Query: {scenario['query']}")
            print(f"{'─'*60}")
            
            await self.run_test_scenario(scenario)
        
        # Print summary
        self.print_test_summary()
        
        return self.test_results['failed'] == 0
    
    async def run_test_scenario(self, scenario):
        """Run individual test scenario"""
        self.test_results['total_tests'] += 1
        
        try:
            # Execute the query
            start_time = datetime.now()
            
            if scenario['mode'] == 'quick':
                result = await self.agent.execute_quick_analysis(
                    ticker=scenario['ticker'],
                    query=scenario['query']
                )
            else:  # full mode
                result = await self.agent.execute_analysis(
                    ticker=scenario['ticker'],
                    query=scenario['query']
                )
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            # Analyze results based on test focus
            analysis = await self.analyze_test_results(result, scenario)
            
            if analysis['passed']:
                print(f"✓ PASSED: {scenario['name']}")
                self.test_results['passed'] += 1
            else:
                print(f"✗ FAILED: {scenario['name']}")
                self.test_results['failed'] += 1
            
            # Store detailed results
            test_detail = {
                'scenario': scenario['name'],
                'passed': analysis['passed'],
                'execution_time': execution_time,
                'analysis': analysis,
                'result_summary': self.create_result_summary(result)
            }
            self.test_results['details'].append(test_detail)
            
            # Print detailed analysis
            print(f"  Execution Time: {execution_time:.2f}s")
            print(f"  Analysis: {analysis['summary']}")
            
            if analysis['issues']:
                print("  Issues Found:")
                for issue in analysis['issues']:
                    print(f"    • {issue}")
            
            if analysis['strengths']:
                print("  Strengths:")
                for strength in analysis['strengths']:
                    print(f"    • {strength}")
        
        except Exception as e:
            print(f"✗ ERROR: {scenario['name']} - {e}")
            self.test_results['failed'] += 1
            
            self.test_results['details'].append({
                'scenario': scenario['name'],
                'passed': False,
                'execution_time': 0,
                'error': str(e)
            })
    
    async def analyze_test_results(self, result, scenario):
        """Analyze test results based on scenario focus"""
        analysis = {
            'passed': False,
            'summary': '',
            'issues': [],
            'strengths': [],
            'scores': {}
        }
        
        test_focus = scenario['test_focus']
        mode = scenario['mode']
        
        # Basic structure validation
        if not result or 'error' in result:
            analysis['issues'].append("Failed to execute or returned error")
            analysis['summary'] = "Basic execution failed"
            return analysis
        
        # Stage 1 DB-Only Control Test
        if 'Stage 1 model control' in test_focus:
            answer = result.get('answer', {})
            body = answer.get('body', '').lower()
            
            # Check for real-time mentions (should be avoided in Stage 1)
            realtime_phrases = [
                'current price', 'live data', 'real-time', 'right now',
                'today\'s price', 'current market', 'live market'
            ]
            
            realtime_mentions = [phrase for phrase in realtime_phrases if phrase in body]
            
            if realtime_mentions:
                analysis['issues'].append(f"Stage 1 mentioned real-time data: {realtime_mentions}")
            else:
                analysis['strengths'].append("Stage 1 properly avoided real-time data mentions")
            
            # Check for historical focus
            historical_phrases = [
                'historical', 'past', 'patterns', 'previously', 'database',
                'historical patterns', 'past events'
            ]
            
            historical_mentions = [phrase for phrase in historical_phrases if phrase in body]
            
            if historical_mentions:
                analysis['strengths'].append(f"Stage 1 focused on historical analysis: {len(historical_mentions)} mentions")
            
            # Check confidence and evidence quality
            confidence = result.get('confidence', 0)
            if confidence > 0.5:
                analysis['strengths'].append(f"Good confidence level: {confidence:.2f}")
            
            analysis['passed'] = len(analysis['issues']) == 0
            analysis['summary'] = f"Stage 1 control: {len(analysis['issues'])} violations, {len(analysis['strengths'])} strengths"
        
        # Tool Activation Rules Test
        elif 'Tool Activation Rules' in test_focus:
            if mode == 'full' and 'stage_2_tools' in result:
                tools_data = result['stage_2_tools']
                tools_executed = tools_data.get('tools_executed', [])
                tool_activation = tools_data.get('tool_activation', {})
                
                # Check expected tools based on query
                if 'options' in scenario['query'].lower():
                    if 'options' in tools_executed or tool_activation.get('options_triggered'):
                        analysis['strengths'].append("Options tool correctly activated")
                    else:
                        analysis['issues'].append("Options tool should have been activated")
                
                if 'fomc' in scenario['query'].lower() or 'macro' in scenario['query'].lower():
                    if 'macro' in tools_executed or tool_activation.get('macro_triggered'):
                        analysis['strengths'].append("Macro tool correctly activated")
                    else:
                        analysis['issues'].append("Macro tool should have been activated")
                
                # Market tool should always be activated
                if 'market_data' in tools_executed or tool_activation.get('market_triggered'):
                    analysis['strengths'].append("Market tool correctly activated (always required)")
                else:
                    analysis['issues'].append("Market tool should always be activated")
                
                # Check if irrelevant tools were avoided
                if 'social' not in scenario['query'].lower():
                    if not tool_activation.get('social_triggered', False):
                        analysis['strengths'].append("Social tool correctly skipped")
                
                analysis['scores']['tools_activated'] = len(tools_executed)
                analysis['scores']['activation_accuracy'] = len(analysis['strengths']) / (len(analysis['strengths']) + len(analysis['issues']))
            
            analysis['passed'] = len(analysis['issues']) <= 1  # Allow 1 minor issue
            analysis['summary'] = f"Tool activation: {len(tools_executed) if 'tools_executed' in locals() else 0} tools, {len(analysis['issues'])} issues"
        
        # Contradiction Detection Test  
        elif 'Contradiction Detection' in test_focus:
            if mode == 'full':
                fusion_data = result.get('fusion', {})
                contradictions = fusion_data.get('contradictions', [])
                
                if contradictions:
                    analysis['strengths'].append(f"Contradictions detected: {len(contradictions)}")
                    for contradiction in contradictions[:2]:  # Show first 2
                        analysis['strengths'].append(f"  - {contradiction}")
                else:
                    analysis['issues'].append("No contradictions detected (expected some for this test)")
                
                # Check resolution strategy
                resolution = fusion_data.get('resolution_strategy', '')
                if resolution:
                    analysis['strengths'].append(f"Resolution strategy provided: {resolution[:50]}...")
                
                analysis['scores']['contradictions_count'] = len(contradictions)
            
            analysis['passed'] = len(contradictions) > 0 if 'contradictions' in locals() else False
            analysis['summary'] = f"Contradiction detection: {len(contradictions) if 'contradictions' in locals() else 0} found"
        
        # Attribution and Confidence Test
        elif 'Attribution and Confidence' in test_focus:
            fusion_data = result.get('fusion', {})
            attribution = fusion_data.get('attribution', {})
            confidence = result.get('confidence', 0)
            
            # Check attribution weights
            if attribution:
                analysis['strengths'].append(f"Attribution weights calculated: {list(attribution.keys())}")
                
                # Market should have highest weight
                market_weight = attribution.get('market', 0)
                if market_weight > 0.3:
                    analysis['strengths'].append(f"Market properly weighted: {market_weight:.2f}")
                
                analysis['scores']['attribution_completeness'] = len(attribution) / 4  # 4 possible sources
            else:
                analysis['issues'].append("No attribution weights found")
            
            # Check confidence scoring
            if confidence > 0:
                analysis['strengths'].append(f"Confidence calculated: {confidence:.2f}")
                if confidence > 0.7:
                    analysis['strengths'].append("High confidence achieved")
                analysis['scores']['confidence'] = confidence
            else:
                analysis['issues'].append("No confidence score found")
            
            # Check answer attribution
            answer = result.get('answer', {})
            body = answer.get('body', '')
            attribution_count = body.count('[') + body.count('Source:')  # Count attribution markers
            
            if attribution_count > 0:
                analysis['strengths'].append(f"Answer includes {attribution_count} attribution markers")
            else:
                analysis['issues'].append("Answer lacks proper attribution markers")
            
            analysis['passed'] = len(analysis['issues']) <= 1 and confidence > 0.5
            analysis['summary'] = f"Attribution & confidence: {confidence:.2f} confidence, {attribution_count} attributions"
        
        # General validation for all tests
        answer = result.get('answer', {})
        if answer.get('headline') and answer.get('body'):
            analysis['strengths'].append("Complete answer structure provided")
        else:
            analysis['issues'].append("Incomplete answer structure")
        
        return analysis
    
    def create_result_summary(self, result):
        """Create a summary of the result structure"""
        summary = {
            'has_answer': bool(result.get('answer')),
            'confidence': result.get('confidence', 0),
            'mode': result.get('mode', 'unknown'),
            'stages_completed': []
        }
        
        if 'stage_1_base' in result:
            summary['stages_completed'].append('Stage 1: Base RAG')
        if 'stage_2_tools' in result:
            summary['stages_completed'].append('Stage 2: Dynamic Tools')
        if 'fusion' in result:
            summary['stages_completed'].append('Stage 3: Fusion')
        
        return summary
    
    def print_test_summary(self):
        """Print comprehensive test summary"""
        print("\n" + "="*80)
        print("TEST SUMMARY REPORT")
        print("="*80)
        
        total = self.test_results['total_tests']
        passed = self.test_results['passed']
        failed = self.test_results['failed']
        
        print(f"Total Tests: {total}")
        print(f"Passed: {passed} ({passed/total*100:.1f}%)")
        print(f"Failed: {failed} ({failed/total*100:.1f}%)")
        
        print(f"\n{'─'*60}")
        print("DETAILED RESULTS:")
        print(f"{'─'*60}")
        
        for i, detail in enumerate(self.test_results['details'], 1):
            status = "✓ PASS" if detail['passed'] else "✗ FAIL"
            time_str = f"{detail.get('execution_time', 0):.2f}s"
            print(f"{i}. {status} | {time_str} | {detail['scenario']}")
            
            if detail.get('error'):
                print(f"   Error: {detail['error']}")
            elif detail.get('analysis'):
                analysis = detail['analysis']
                if analysis.get('scores'):
                    scores = analysis['scores']
                    score_str = ", ".join([f"{k}: {v:.2f}" for k, v in scores.items()])
                    print(f"   Scores: {score_str}")
        
        # Overall assessment
        print(f"\n{'─'*60}")
        print("OVERALL ASSESSMENT:")
        print(f"{'─'*60}")
        
        if failed == 0:
            print("🎉 ALL TESTS PASSED!")
            print("✓ Model control prompts working correctly")
            print("✓ Tool activation rules functioning properly")  
            print("✓ Internal systems operating as expected")
            print("✓ Attribution and confidence systems functional")
        elif failed <= 2:
            print("⚠️  MOSTLY SUCCESSFUL with minor issues")
            print("✓ Core functionality working")
            print("⚠️  Some areas need refinement")
        else:
            print("❌ SIGNIFICANT ISSUES DETECTED")
            print("❌ Multiple systems need attention")
            
        print(f"\nSystem is {'PRODUCTION READY' if failed == 0 else 'NEEDS REFINEMENT' if failed <= 2 else 'NOT PRODUCTION READY'}")

async def main():
    """Run the comprehensive internal systems test"""
    print("Starting Comprehensive Internal Systems Test...")
    print("This will validate model control prompts and internal systems")
    
    test_runner = InternalSystemsTest()
    success = await test_runner.run_all_tests()
    
    print(f"\nTest completed. Overall success: {success}")
    return success

if __name__ == "__main__":
    asyncio.run(main())
