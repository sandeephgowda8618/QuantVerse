#!/usr/bin/env python3
"""
uRISK ChatBot Test - Demonstrates the complete workflow
"""

import asyncio
import aiohttp
import json
from datetime import datetime, timezone
import uuid

class ChatBotDemo:
    def __init__(self):
        self.base_url = "http://localhost:8001"
        self.session_id = str(uuid.uuid4())[:8]
        
    async def demo_conversation(self):
        print("🚀 uRISK ChatBot Demo")
        print("=" * 50)
        print(f"Session ID: {self.session_id}")
        print(f"Server: {self.base_url}")
        print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
        print()
        
        # Demo queries
        queries = [
            "explain NVDA price movement today",
            "risk assessment for AAPL",
            "options flow analysis for TSLA",
            "news sentiment for MSFT"
        ]
        
        async with aiohttp.ClientSession() as session:
            for i, query in enumerate(queries, 1):
                print(f"🗨️  Query {i}: {query}")
                print("⏳ Processing...")
                
                start_time = datetime.now(timezone.utc)
                
                try:
                    payload = {
                        "query": query,
                        "user_id": f"demo_user",
                        "session_id": self.session_id
                    }
                    
                    async with session.post(f"{self.base_url}/urisk/analyze", json=payload) as response:
                        if response.status == 200:
                            data = await response.json()
                            processing_time = (datetime.now(timezone.utc) - start_time).total_seconds()
                            
                            # Extract results
                            natural_lang = data.get("natural_language", {})
                            structured = data.get("structured", {})
                            
                            print(f"✅ Analysis Complete ({processing_time:.2f}s)")
                            print(f"📊 {natural_lang.get('headline', 'Analysis Complete')}")
                            print(f"🎯 Confidence: {natural_lang.get('confidence', 0):.1%}")
                            
                            # Show agent performance
                            agents = structured.get("agents", [])
                            print(f"🤖 Agents: {len(agents)} executed")
                            for agent in agents[:3]:  # Show top 3
                                name = agent.get('agent_name', '').title()
                                conf = agent.get('confidence', 0)
                                print(f"  • {name}: {conf:.1%}")
                            
                            print("📋 Key Finding:")
                            summary = natural_lang.get('summary', 'No summary available')
                            print(f"   {summary[:150]}{'...' if len(summary) > 150 else ''}")
                            
                        else:
                            print(f"❌ API Error: {response.status}")
                            
                except Exception as e:
                    print(f"❌ Error: {e}")
                
                print("-" * 50)
                print()
        
        print("🎉 Demo Complete!")
        print(f"💾 Session logs would be saved to: urisk_session_{self.session_id}_*.log")
        print("📝 In real usage, all agent steps are logged in detail")

async def main():
    demo = ChatBotDemo()
    await demo.demo_conversation()

if __name__ == "__main__":
    asyncio.run(main())
