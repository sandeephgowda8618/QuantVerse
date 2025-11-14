#!/usr/bin/env python3
"""Test script to verify the uRISK system returns specific, detailed responses."""

import requests
import json
import time

# Start the API server if not running
def test_api_responses():
    """Test various queries via the API to ensure detailed responses."""
    
    base_url = "http://localhost:8001"
    
    test_queries = [
        "what is the max price of NVDA today",
        "what is the current price of AAPL",
        "what's the latest news on TSLA",
        "what is the risk assessment for MSFT",
        "show me options flow for SPY"
    ]
    
    print("🧪 Testing uRISK API Responses")
    print("=" * 60)
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n📝 Test {i}: {query}")
        print("-" * 50)
        
        try:
            response = requests.post(
                f"{base_url}/query",
                json={"query": query},
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                
                # Print the response in a readable format
                print(f"✅ Status: {response.status_code}")
                print(f"📊 Response type: {type(result)}")
                
                if isinstance(result, dict):
                    if "response" in result:
                        print(f"🔍 Response: {result['response'][:500]}...")
                    if "agents_used" in result:
                        print(f"🤖 Agents used: {result['agents_used']}")
                    if "metrics" in result:
                        print(f"📈 Metrics: {result['metrics']}")
                else:
                    print(f"📄 Full response: {str(result)[:500]}...")
                    
                # Check if response is specific and not generic
                response_text = str(result).lower()
                if any(generic in response_text for generic in [
                    "i don't have", "unable to provide", "not available",
                    "cannot determine", "general information"
                ]):
                    print("⚠️  WARNING: Response appears generic")
                else:
                    print("✅ Response appears specific and detailed")
                    
            else:
                print(f"❌ Error: {response.status_code} - {response.text}")
                
        except requests.exceptions.ConnectionError:
            print("❌ Connection error - API server may not be running")
            break
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            
        time.sleep(1)  # Brief pause between requests

if __name__ == "__main__":
    test_api_responses()
