#!/usr/bin/env python3
"""
Interactive uRISK ChatBot Launcher
"""

import os
import sys

def main():
    print("🚀 Starting uRISK Interactive ChatBot...")
    print(f"📁 Log files will be created in: {os.getcwd()}")
    print("🔗 Server: http://localhost:8001")
    print("📋 Commands: explain, risk, flow, news, scan, help, exit")
    print("=" * 60)
    
    # Add the project to Python path
    sys.path.insert(0, os.path.abspath('.'))
    
    try:
        # Import and run the chatbot
        from urisk_chatbot import uRISKChatBot
        import asyncio
        
        async def run_chatbot():
            async with uRISKChatBot() as chatbot:
                await chatbot.run_interactive()
        
        asyncio.run(run_chatbot())
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Make sure you're in the right directory and dependencies are installed")
    except KeyboardInterrupt:
        print("\n👋 ChatBot terminated by user")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    main()
