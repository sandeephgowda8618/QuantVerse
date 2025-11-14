#!/usr/bin/env python3
"""
Quick test of the uRISK ChatBot functionality
"""

import asyncio
import aiohttp
import json

async def test_chatbot():
    print("🧪 Testing uRISK ChatBot API Integration")
    print("=" * 50)
    
    # Test API call
    payload = {
        "query": "explain NVDA price movement with news and sentiment",
        "ticker": "NVDA",
        "user_id": "test_user",
        "session_id": "test_session"
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            print("📡 Calling /urisk/analyze endpoint...")
            async with session.post("http://localhost:8001/urisk/analyze", json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    print("✅ API call successful!")
                    
                    # Extract key information
                    natural_lang = data.get("natural_language", {})
                    structured = data.get("structured", {})
                    
                    print(f"\n📊 HEADLINE: {natural_lang.get('headline', 'N/A')}")
                    print(f"📝 SUMMARY: {natural_lang.get('summary', 'N/A')[:200]}...")
                    print(f"🎯 CONFIDENCE: {natural_lang.get('confidence', 0):.1%}")
                    
                    # Show agents
                    agents = structured.get("agents", [])
                    print(f"\n🤖 AGENTS EXECUTED: {len(agents)}")
                    for agent in agents:
                        name = agent.get('agent_name', '').title()
                        conf = agent.get('confidence', 0)
                        finding = agent.get('key_finding', '')[:50] + "..." if len(agent.get('key_finding', '')) > 50 else agent.get('key_finding', '')
                        print(f"  • {name}: {conf:.1%} - {finding}")
                    
                    # Attribution
                    attribution = structured.get("attribution", {})
                    if attribution:
                        print(f"\n📈 ATTRIBUTION:")
                        for agent, weight in sorted(attribution.items(), key=lambda x: x[1], reverse=True):
                            print(f"  • {agent.title()}: {weight:.1%}")
                    
                    print(f"\n✅ ChatBot API integration working perfectly!")
                    return True
                    
                else:
                    print(f"❌ API error: {response.status}")
                    error_text = await response.text()
                    print(f"Error details: {error_text}")
                    return False
                    
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(test_chatbot())
    print(f"\n{'🎉 SUCCESS!' if success else '❌ FAILED'}")
