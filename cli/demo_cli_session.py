#!/usr/bin/env python3
"""
uRISK CLI Demo - Shows the terminal interface in action
This simulates how users will interact with the system
"""

import asyncio
import json
from datetime import datetime

# Simulate CLI commands and responses
class uRISKCLIDemo:
    
    def __init__(self):
        self.session_history = []
    
    async def simulate_session(self):
        """Simulate a realistic CLI session"""
        
        print("🚀 uRISK Terminal v1.0 - Financial Intelligence CLI")
        print("=" * 60)
        print("Type commands like: 'explain nvda drop today', 'risk aapl', 'flow tsla'")
        print("=" * 60)
        
        # Simulate user commands
        commands = [
            "explain nvda drop today",
            "risk aapl",
            "flow tsla",
            "macro gap spy tomorrow",
            "stream nvda"
        ]
        
        for i, command in enumerate(commands, 1):
            await self.process_command(command, i)
            print()  # Spacing between commands
    
    async def process_command(self, command: str, session_num: int):
        """Process a single CLI command"""
        
        print(f"uRISK[{session_num}]> {command}")
        print()
        
        # Simulate thinking/processing
        await asyncio.sleep(0.5)  # Brief pause for realism
        
        # Route based on command type
        if "explain" in command:
            await self.handle_explain_command(command)
        elif "risk" in command:
            await self.handle_risk_command(command)
        elif "flow" in command:
            await self.handle_flow_command(command)
        elif "macro" in command or "gap" in command:
            await self.handle_macro_command(command)
        elif "stream" in command:
            await self.handle_stream_command(command)
        else:
            await self.handle_general_command(command)
    
    async def handle_explain_command(self, command: str):
        """Simulate multi-agent explanation"""
        
        # Show agent execution progress
        agents = ["Market Agent", "News Agent", "Options Agent", "DB-RAG Agent"]
        
        print("🔄 Analyzing...")
        for agent in agents:
            print(f"   [{agent}] ✔ Completed")
            await asyncio.sleep(0.2)
        
        print("   [Fusion] ✔ Attribution calculated")
        print("   [Narrative] ✔ Response generated")
        print()
        
        # Show results
        print("📊 **Analysis Results:**")
        print()
        print("**Key Finding:**")
        print("NVDA dropped 3.1% due to regulatory headlines about EU probe into")
        print("driver-assist features, combined with heavy institutional selling.")
        print()
        print("**Confidence:** 0.84 (High)")
        print()
        print("**Evidence by Source:**")
        print("• Market Data (45%): 3.8x volume spike, -1.7σ VWAP deviation")
        print("• News Analysis (35%): EU regulatory probe headlines at 10:03 AM")  
        print("• Options Flow (15%): Unusual put activity in weekly expiries")
        print("• DB Knowledge (5%): Historical pattern shows 2-3 week recovery")
        print()
        print("**Risk Factors:** Regulatory uncertainty, liquidity pressure")
        print("**Time Window:** 2025-11-14 10:00-10:15 UTC")
    
    async def handle_risk_command(self, command: str):
        """Simulate risk assessment"""
        
        print("🔄 Computing multi-layered risk assessment...")
        await asyncio.sleep(0.8)
        
        print("📊 **Risk Assessment - AAPL:**")
        print()
        print("**Overall Risk Score:** 0.45/1.0 (Moderate)")
        print()
        print("**Risk Breakdown:**")
        print("• Liquidity Risk:    ████░░░░░░ 0.30 (Low)")
        print("• Regulatory Risk:   ██████░░░░ 0.60 (Moderate)")  
        print("• Market Risk:       ████░░░░░░ 0.40 (Low)")
        print("• Counterparty Risk: ██░░░░░░░░ 0.20 (Low)")
        print("• FX Risk:           ███░░░░░░░ 0.25 (Low)")
        print()
        print("**Key Risk Driver:** EU regulatory investigations")
        print("**Confidence:** 0.80")
    
    async def handle_flow_command(self, command: str):
        """Simulate options flow analysis"""
        
        print("🔄 Analyzing options flow and institutional positioning...")
        await asyncio.sleep(0.6)
        
        print("📊 **Options Flow Analysis - TSLA:**")
        print()
        print("**Unusual Activity Detected:**")
        print("• Put/Call Ratio: 1.95 (Elevated)")
        print("• IV Percentile: 68% (High)")
        print("• Block Trades: 3 large transactions detected")
        print()
        print("**Key Flows:**")
        print("• 2,500 TSLA Dec 220 Puts opened at $8.50")
        print("• 1,200 TSLA Weekly 230 Calls sold")  
        print("• Large straddle position established at 225 strike")
        print()
        print("**Institutional Signal:** Defensive positioning with upside hedging")
        print("**Confidence:** 0.75")
    
    async def handle_macro_command(self, command: str):
        """Simulate macro analysis"""
        
        print("🔄 Analyzing macro factors and overnight gap probability...")
        await asyncio.sleep(0.7)
        
        print("📊 **Macro Gap Forecast - SPY:**")
        print()
        print("**Next Session Gap Probability:**")
        print("• Gap Up >0.5%:   ████░░░░░░ 25%")
        print("• Flat (-0.5 to +0.5%): ██████████ 60%")
        print("• Gap Down >0.5%: ██░░░░░░░░ 15%")
        print()
        print("**Key Drivers:**")
        print("• FOMC Minutes release at 2:00 PM")
        print("• Futures currently -0.2% vs cash close")  
        print("• VIX: 18.2 (Moderate uncertainty)")
        print()
        print("**Historical Context:** Similar setups gap flat 65% of the time")
        print("**Confidence:** 0.70")
    
    async def handle_stream_command(self, command: str):
        """Simulate real-time streaming mode"""
        
        print("🔄 Entering real-time streaming mode for NVDA...")
        print("📡 **Live Updates** (every 10 seconds)")
        print("Press Ctrl+C to exit streaming mode")
        print()
        
        # Simulate 3 updates
        for i in range(3):
            timestamp = datetime.now().strftime("%H:%M:%S")
            price_change = ["+0.15%", "-0.08%", "+0.22%"][i]
            sentiment = ["0.3", "-0.1", "0.6"][i]
            
            print(f"[{timestamp}] NVDA: $275.25 ({price_change}) | Sentiment: {sentiment} | Volume: 1.2M")
            
            if i == 0:
                print("   🔥 Social spike detected: +340% Reddit mentions")
            elif i == 1:
                print("   📰 News: Analyst upgrade from Morgan Stanley")
            elif i == 2:
                print("   ⚡ Options: Unusual call activity in 280 strike")
            
            await asyncio.sleep(2)  # Simulate 10s updates (faster for demo)
        
        print()
        print("📊 **Session Summary:** Net +0.29% | Sentiment improved | No major risks")
    
    async def handle_general_command(self, command: str):
        """Handle other commands"""
        print("🤖 Processing request...")
        await asyncio.sleep(0.5)
        print(f"Executed: {command}")

async def main():
    """Run the CLI demo"""
    demo = uRISKCLIDemo()
    await demo.simulate_session()
    
    print()
    print("=" * 60)
    print("✅ CLI Demo Complete!")
    print()
    print("💡 **Next Steps:**")
    print("1. Run: python -m cli.urisk_cli")
    print("2. Start backend: python -m backend.app")
    print("3. Begin live trading analysis!")

if __name__ == "__main__":
    asyncio.run(main())
