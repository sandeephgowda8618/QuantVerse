"""
uRISK Terminal CLI - Beautiful Interactive Financial Intelligence Interface
Real-time multi-agent analysis from your terminal, like ChatGPT for financial markets.
"""

import asyncio
import aiohttp
import json
import uuid
import re
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path

# Rich imports for beautiful terminal UI
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.text import Text
from rich.prompt import Prompt
from rich.markdown import Markdown
from rich.columns import Columns
from rich.align import Align

console = Console()

class uRISKCLI:
    """
    🎯 uRISK Terminal - Multi-Agent Financial Intelligence CLI
    
    Beautiful, interactive terminal interface that provides:
    - Real-time multi-agent analysis
    - Session memory and context
    - Bloomberg-quality insights
    - Streaming agent progress
    """
    
    def __init__(self):
        self.base_url = "http://localhost:8003"
        self.session_id = str(uuid.uuid4())
        self.user_id = "cli_user"
        self.current_symbol = None
        self.conversation_history = []
        
        # Session directory
        self.session_dir = Path.home() / ".urisk_sessions"
        self.session_dir.mkdir(exist_ok=True)
        
    def display_banner(self):
        """Show the beautiful uRISK banner"""
        banner = """
╔══════════════════════════════════════════════════════════════════════════════════════╗
║  🎯 uRISK - Multi-Agent Financial Intelligence System                                ║  
║  ═══════════════════════════════════════════════════                                ║
║  💡 Ask me anything about stocks, markets, risk, or trading                         ║
║  🤖 Powered by 7 AI agents + LangGraph + Ollama                                     ║
║                                                                                      ║
║  Commands: explain, scan, risk, flow, macro-gap, stream, help, quit                 ║
╚══════════════════════════════════════════════════════════════════════════════════════╝
        """
        console.print(banner, style="bold cyan")
        
    def display_help(self):
        """Show available commands"""
        help_table = Table(title="🎯 uRISK Commands", show_header=True, header_style="bold magenta")
        help_table.add_column("Command", style="cyan", no_wrap=True)
        help_table.add_column("Description", style="white")
        help_table.add_column("Example", style="dim")
        
        commands = [
            ("explain", "Explain price movements with multi-agent analysis", "explain nvda drop today"),
            ("scan", "Full multi-agent analysis of a symbol", "scan tsla"),
            ("risk", "Risk assessment analysis", "risk apple"),
            ("flow", "Options flow analysis", "flow nvda"),
            ("macro-gap", "Macro-driven gap prediction", "macro-gap spy"),
            ("stream", "Real-time streaming mode", "stream nvda"),
            ("help", "Show this help message", "help"),
            ("clear", "Clear conversation history", "clear"),
            ("quit/exit", "Exit uRISK", "quit")
        ]
        
        for cmd, desc, example in commands:
            help_table.add_row(cmd, desc, example)
            
        console.print(help_table)
        
    async def make_request(self, query: str, ticker: Optional[str] = None) -> Dict[str, Any]:
        """Make request to uRISK API"""
        payload = {
            "query": query,
            "ticker": ticker,
            "user_id": self.user_id,
            "session_id": self.session_id
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{self.base_url}/urisk/analyze", json=payload) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        error_text = await response.text()
                        return {"error": f"API Error {response.status}: {error_text}"}
        except Exception as e:
            return {"error": f"Connection error: {str(e)}"}
    
    def extract_symbol(self, text: str) -> Optional[str]:
        """Extract stock symbol from text"""
        # Common patterns for stock symbols
        patterns = [
            r'\b([A-Z]{1,5})\b(?=\s|$)',  # Standard symbols like NVDA, AAPL
            r'\$([A-Z]{1,5})\b',          # $NVDA format
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text.upper())
            if matches:
                return matches[0]
        return None
    
    def display_response(self, response: Dict[str, Any]):
        """Display the API response in a beautiful format"""
        if "error" in response:
            console.print(f"[red]❌ Error: {response['error']}[/red]")
            return
            
        # Main summary
        summary = response.get("summary", "Analysis complete")
        console.print(Panel(
            Text(summary, style="bold white"),
            title="🎯 Analysis Result",
            border_style="green",
            padding=(1, 2)
        ))
        
        # Confidence and execution time
        confidence = response.get("confidence_score", 0.0)
        exec_time = response.get("execution_time", 0.0)
        
        confidence_color = "green" if confidence > 0.7 else "yellow" if confidence > 0.4 else "red"
        console.print(f"[{confidence_color}]📊 Confidence: {confidence:.1%}[/{confidence_color}] | "
                     f"[dim]⚡ Executed in {exec_time:.2f}s[/dim]")
        
        # Agent breakdown table
        if "raw_agent_data" in response and response["raw_agent_data"]:
            agent_table = Table(title="🤖 Agent Analysis", show_header=True, header_style="bold blue")
            agent_table.add_column("Agent", style="cyan", no_wrap=True)
            agent_table.add_column("Confidence", style="green")
            agent_table.add_column("Key Finding", style="white", max_width=60)
            
            for agent in response["raw_agent_data"]:
                agent_name = agent.get("agent_name", "Unknown").title()
                agent_confidence = f"{agent.get('confidence', 0):.1%}"
                key_finding = agent.get("key_finding", "No finding")[:60] + "..." if len(agent.get("key_finding", "")) > 60 else agent.get("key_finding", "")
                agent_table.add_row(agent_name, agent_confidence, key_finding)
            
            console.print(agent_table)
        
        # Key findings
        if "key_findings" in response and response["key_findings"]:
            console.print("\n[bold yellow]💡 Key Findings:[/bold yellow]")
            for i, finding in enumerate(response["key_findings"], 1):
                console.print(f"  {i}. {finding}")
        
        # Attribution (if available)
        if "attribution" in response and response["attribution"]:
            console.print("\n[bold magenta]🔍 Source Attribution:[/bold magenta]")
            for source, weight in response["attribution"].items():
                bar_length = int(weight * 20)  # Scale to 20 chars
                bar = "█" * bar_length + "░" * (20 - bar_length)
                console.print(f"  {source.title()}: [{weight:.1%}] {bar}")
        
        # Risk assessment (if available)
        if response.get("risk_assessment"):
            console.print(Panel(
                response["risk_assessment"],
                title="⚠️ Risk Assessment",
                border_style="yellow"
            ))
            
        # Contradictions (if any)
        if "contradictions" in response and response["contradictions"]:
            console.print("\n[bold red]⚠️ Detected Contradictions:[/bold red]")
            for contradiction in response["contradictions"]:
                console.print(f"  • {contradiction}")
        
        console.print()  # Add spacing
    
    async def handle_query(self, query: str):
        """Handle a user query with loading animation"""
        # Extract symbol if present
        symbol = self.extract_symbol(query)
        if symbol:
            self.current_symbol = symbol
            
        # Show loading animation
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True
        ) as progress:
            task = progress.add_task("🧠 Analyzing with multi-agent system...", total=None)
            
            # Make the request
            response = await self.make_request(query, symbol)
            
            progress.update(task, description="✅ Analysis complete!")
            
        # Display the response
        self.display_response(response)
        
        # Save to conversation history
        self.conversation_history.append({
            "timestamp": datetime.now().isoformat(),
            "query": query,
            "symbol": symbol,
            "response_summary": response.get("summary", "")[:100]
        })
    
    async def run(self):
        """Main CLI loop"""
        self.display_banner()
        
        # Check API health
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/health") as response:
                    if response.status != 200:
                        console.print("[red]❌ Unable to connect to uRISK API. Make sure the server is running on port 8003.[/red]")
                        return
        except:
            console.print("[red]❌ Unable to connect to uRISK API. Make sure the server is running on port 8003.[/red]")
            return
            
        console.print("[green]✅ Connected to uRISK API[/green]")
        console.print("[dim]Type 'help' for commands or just ask about any stock![/dim]\n")
        
        while True:
            try:
                # Get user input
                query = Prompt.ask(
                    f"[bold cyan]uRISK[/bold cyan][dim]({self.current_symbol or 'ready'})[/dim]",
                    console=console
                ).strip()
                
                if not query:
                    continue
                    
                # Handle special commands
                if query.lower() in ["quit", "exit", "q"]:
                    console.print("[green]👋 Thanks for using uRISK![/green]")
                    break
                elif query.lower() == "help":
                    self.display_help()
                    continue
                elif query.lower() == "clear":
                    console.clear()
                    self.conversation_history = []
                    self.display_banner()
                    console.print("[green]🧹 Conversation history cleared![/green]\n")
                    continue
                    
                # Handle the query
                await self.handle_query(query)
                
            except KeyboardInterrupt:
                console.print("\n[yellow]👋 Goodbye![/yellow]")
                break
            except Exception as e:
                console.print(f"[red]❌ Error: {e}[/red]")

def main():
    """Entry point for the CLI"""
    cli = uRISKCLI()
    asyncio.run(cli.run())

if __name__ == "__main__":
    main()
