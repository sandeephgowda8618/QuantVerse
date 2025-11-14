"""
Main entry point for the uRISK application.
This file can start either the CLI (recommended for agent/LLM workflows) or the FastAPI server (for API/chatbot interface).

Usage:
    python main.py cli    # Start the CLI (recommended)
    python main.py api    # Start the FastAPI server
    python main.py        # Default: Start the CLI
"""

import sys
import os
import asyncio

# Add the current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))


def start_cli():
    """Start the uRISK CLI interface (runs all agents and LLMs)"""
    try:
        from cli.urisk_cli import main as cli_main
        print("🚀 Starting uRISK Terminal CLI...")
        asyncio.run(cli_main())
    except ImportError as e:
        print(f"❌ Error importing CLI: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error running CLI: {e}")
        sys.exit(1)

def start_api():
    """Start the FastAPI server (API/chatbot interface)"""
    try:
        import uvicorn
        print("🚀 Starting QuantVerse uRISK Server (API mode)...")
        print("📊 Access API documentation at: http://127.0.0.1:8001/docs")
        print("💬 Chat interface will be available at: http://127.0.0.1:8001/chat")
        uvicorn.run(
            "backend.app:app",
            host="127.0.0.1",
            port=8001,
            reload=True,
            log_level="info"
        )
    except ImportError as e:
        print(f"❌ Error importing backend app: {e}")
        print("💡 Make sure you have installed all requirements: pip install -r requirements.txt")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error starting server: {e}")
        sys.exit(1)

def main():
    """Main entry point: choose CLI or API based on argument"""
    if len(sys.argv) > 1:
        mode = sys.argv[1].lower()
        if mode == "cli":
            start_cli()
        elif mode == "api":
            start_api()
        else:
            print(f"❌ Unknown mode: {mode}. Use 'cli' or 'api'.")
            sys.exit(1)
    else:
        # Default: start CLI
        start_cli()

if __name__ == "__main__":
    main()
