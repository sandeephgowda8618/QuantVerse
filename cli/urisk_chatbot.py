"""
uRISK ChatBot CLI - Comprehensive Terminal Interface with Detailed Logging
Real-time financial intelligence chatbot powered by LangGraph + 7 agents + 4 RAG modules
"""

import asyncio
import aiohttp
import json
import sys
import os
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional
import logging

# Enhanced imports
try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.markdown import Markdown
    from rich.live import Live
    from rich.layout import Layout
    from rich.align import Align
    from rich import print as rprint
    from rich.text import Text
    RICH_AVAILABLE = True
except ImportError:
    print("⚠️  Installing rich for better terminal experience...")
    os.system("pip install rich")
    try:
        from rich.console import Console
        from rich.table import Table
        from rich.panel import Panel
        from rich.progress import Progress, SpinnerColumn, TextColumn  
        from rich.markdown import Markdown
        from rich.live import Live
        from rich.layout import Layout
        from rich.align import Align
        from rich import print as rprint
        from rich.text import Text
        RICH_AVAILABLE = True
    except ImportError:
        RICH_AVAILABLE = False
        print("❌ Could not install rich. Using basic terminal output.")

class VerboseLogger:
    """
    Detailed session logger that captures every step of the analysis
    """
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.log_file = f"urisk_session_{session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        self.log_path = os.path.join(os.getcwd(), self.log_file)
        
        # Setup logging
        self.logger = logging.getLogger(f"urisk_session_{session_id}")
        self.logger.setLevel(logging.INFO)
        
        # File handler with detailed formatting
        file_handler = logging.FileHandler(self.log_path)
        file_handler.setLevel(logging.INFO)
        
        formatter = logging.Formatter(
            '%(asctime)s | %(levelname)s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
        
        # Start session log
        self.log_event("SESSION_START", "uRISK ChatBot session initiated", {
            "session_id": session_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "log_file": self.log_path
        })
    
    def log_event(self, event_type: str, message: str, data: Optional[Dict] = None):
        """Log a detailed event with structured data"""
        log_entry = {
            "event_type": event_type,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data or {}
        }
        
        self.logger.info(f"{event_type}: {message} | DATA: {json.dumps(data or {}, default=str)}")
    
    def log_query(self, query: str, extracted_symbol: Optional[str] = None):
        """Log user query with analysis"""
        self.log_event("USER_QUERY", f"User asked: {query}", {
            "query": query,
            "extracted_symbol": extracted_symbol,
            "query_length": len(query)
        })
    
    def log_agent_start(self, agent_name: str, confidence_prediction: float = None):
        """Log when an agent starts processing"""
        self.log_event("AGENT_START", f"Starting {agent_name} agent", {
            "agent": agent_name,
            "predicted_confidence": confidence_prediction
        })
    
    def log_api_call(self, provider: str, endpoint: str, params: Dict, status: int, response_data: Any = None):
        """Log detailed API call information"""
        self.log_event("API_CALL", f"{provider} API call to {endpoint}", {
            "provider": provider,
            "endpoint": endpoint,
            "params": params,
            "status": status,
            "response_size": len(str(response_data)) if response_data else 0,
            "response_preview": str(response_data)[:200] + "..." if response_data and len(str(response_data)) > 200 else str(response_data)
        })
    
    def log_api_fallback(self, failed_provider: str, next_provider: str, error: str):
        """Log API fallback events"""
        self.log_event("API_FALLBACK", f"Falling back from {failed_provider} to {next_provider}", {
            "failed_provider": failed_provider,
            "next_provider": next_provider,
            "error": error
        })
    
    def log_data_processing(self, data_type: str, count: int, source: str, processing_details: Optional[Dict] = None):
        """Log data processing steps"""
        self.log_event("DATA_PROCESSING", f"Processed {count} {data_type} items from {source}", {
            "data_type": data_type,
            "count": count,
            "source": source,
            "details": processing_details or {}
        })
    
    def log_agent_complete(self, agent_name: str, confidence: float, evidence_count: int):
        """Log when an agent starts processing"""
        self.log_event("AGENT_START", f"Agent {agent_name} starting analysis", {
            "agent_name": agent_name,
            "predicted_confidence": confidence_prediction
        })
    
    def log_agent_complete(self, agent_name: str, confidence: float, metrics_count: int, evidence_count: int):
        """Log agent completion with results"""
        self.log_event("AGENT_COMPLETE", f"Agent {agent_name} completed", {
            "agent_name": agent_name,
            "confidence": confidence,
            "metrics_count": metrics_count,
            "evidence_count": evidence_count
        })
    
    def log_fusion_start(self, agents_count: int):
        """Log fusion process start"""
        self.log_event("FUSION_START", f"Starting fusion of {agents_count} agent outputs", {
            "agents_count": agents_count
        })
    
    def log_fusion_complete(self, overall_confidence: float, attribution: Dict[str, float]):
        """Log fusion completion"""
        self.log_event("FUSION_COMPLETE", f"Fusion completed with confidence {overall_confidence:.2f}", {
            "overall_confidence": overall_confidence,
            "attribution": attribution
        })
    
    def log_response(self, response: Dict[str, Any], processing_time: float):
        """Log final response"""
        self.log_event("RESPONSE_GENERATED", f"Response generated in {processing_time:.2f}s", {
            "processing_time_seconds": processing_time,
            "response_structure": {
                "has_natural_language": "natural_language" in response,
                "has_structured": "structured" in response,
                "agents_count": len(response.get("structured", {}).get("agents", [])),
                "overall_confidence": response.get("structured", {}).get("overall_confidence", 0)
            }
        })
    
    def log_error(self, error: Exception, context: str = ""):
        """Log errors with context"""
        self.log_event("ERROR", f"Error in {context}: {str(error)}", {
            "error_type": type(error).__name__,
            "error_message": str(error),
            "context": context
        })

class uRISKChatBot:
    """
    Enhanced uRISK ChatBot with comprehensive logging and real-time analysis
    """
    
    def __init__(self, base_url: str = "http://localhost:8003"):
        self.base_url = base_url
        self.session_id = str(uuid.uuid4())[:8]
        self.session = None
        
        # Initialize rich console
        if RICH_AVAILABLE:
            self.console = Console()
        
        # Initialize verbose logger
        self.verbose_logger = VerboseLogger(self.session_id)
        
        # Session state
        self.current_symbol = None
        self.conversation_history = []
        
        # Agent progress tracking
        self.agent_status = {}
        
        self.verbose_logger.log_event("CHATBOT_INIT", "uRISK ChatBot initialized", {
            "base_url": base_url,
            "session_id": self.session_id,
            "rich_available": RICH_AVAILABLE
        })
    
    async def __aenter__(self):
        """Async context manager entry"""
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session and not self.session.closed:
            await self.session.close()
        
        self.verbose_logger.log_event("SESSION_END", "uRISK ChatBot session ended", {
            "conversation_count": len(self.conversation_history),
            "session_duration": "completed"
        })
    
    def display_welcome(self):
        """Display enhanced welcome banner"""
        if RICH_AVAILABLE:
            welcome_text = Text()
            welcome_text.append("🚀 uRISK Financial Intelligence ChatBot\n", style="bold cyan")
            welcome_text.append("Real-time multi-agent analysis powered by LangGraph\n\n", style="dim")
            welcome_text.append("Available Commands:\n", style="bold")
            welcome_text.append("• explain NVDA drop today      - Multi-agent price analysis\n", style="green")
            welcome_text.append("• risk AAPL                   - Comprehensive risk assessment\n", style="green")
            welcome_text.append("• flow TSLA                   - Options flow analysis\n", style="green")
            welcome_text.append("• news MSFT                   - Latest news sentiment\n", style="green")
            welcome_text.append("• scan SPY                    - Full multi-agent scan\n", style="green")
            welcome_text.append("• stream NVDA                 - Real-time streaming mode\n", style="green")
            welcome_text.append("• help                        - Show all commands\n", style="green")
            welcome_text.append("• exit                        - End session\n", style="green")
            welcome_text.append(f"\nSession ID: {self.session_id}\n", style="dim")
            welcome_text.append(f"Logs: {self.verbose_logger.log_path}\n", style="dim")
            
            panel = Panel(welcome_text, title="Welcome to uRISK", border_style="cyan")
            self.console.print(panel)
        else:
            print("🚀 uRISK Financial Intelligence ChatBot")
            print(f"Session ID: {self.session_id}")
            print(f"Logs: {self.verbose_logger.log_path}")
            print("Type 'help' for commands or 'exit' to quit")
    
    async def run_interactive(self):
        """Main interactive chat loop with enhanced features"""
        self.display_welcome()
        
        while True:
            try:
                # Get user input with rich formatting
                if RICH_AVAILABLE:
                    prompt_text = Text()
                    prompt_text.append("uRISK", style="bold green")
                    if self.current_symbol:
                        prompt_text.append(f"({self.current_symbol})", style="dim")
                    prompt_text.append("> ", style="bold green")
                    
                    try:
                        user_input = self.console.input(prompt_text)
                    except EOFError:
                        self.console.print("\\n[bold yellow]Session ended[/]")
                        break
                else:
                    prompt = f"uRISK"
                    if self.current_symbol:
                        prompt += f"({self.current_symbol})"
                    prompt += "> "
                    try:
                        user_input = input(prompt)
                    except EOFError:
                        print("\\nSession ended")
                        break
                
                user_input = user_input.strip()
                
                if not user_input:
                    continue
                
                # Handle exit commands
                if user_input.lower() in ['exit', 'quit', 'bye', 'stop']:
                    if RICH_AVAILABLE:
                        self.console.print("[bold yellow]👋 Goodbye! Check your session log for details.[/]")
                        self.console.print(f"[dim]Log file: {self.verbose_logger.log_path}[/]")
                    else:
                        print("👋 Goodbye!")
                        print(f"Log file: {self.verbose_logger.log_path}")
                    break
                
                # Handle help command
                if user_input.lower() in ['help', '?']:
                    self.show_help()
                    continue
                
                # Process the query
                await self.process_query(user_input)
                
            except KeyboardInterrupt:
                if RICH_AVAILABLE:
                    self.console.print("\\n[yellow]Use 'exit' to quit uRISK[/]")
                else:
                    print("\\nUse 'exit' to quit uRISK")
            except Exception as e:
                self.verbose_logger.log_error(e, "interactive_loop")
                if RICH_AVAILABLE:
                    self.console.print(f"[red]Error: {e}[/]")
                else:
                    print(f"Error: {e}")
    
    async def process_query(self, query: str):
        """Process user query with comprehensive logging and real-time updates"""
        start_time = datetime.now(timezone.utc)
        
        # Extract symbol from query
        extracted_symbol = self._extract_symbol(query)
        
        # Log the query
        self.verbose_logger.log_query(query, extracted_symbol)
        
        # Update current symbol if found
        if extracted_symbol:
            self.current_symbol = extracted_symbol
        
        # Add to conversation history
        self.conversation_history.append({
            'timestamp': start_time.isoformat(),
            'query': query,
            'symbol': extracted_symbol
        })
        
        try:
            # Show processing indicator
            if RICH_AVAILABLE:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=self.console,
                ) as progress:
                    task = progress.add_task(f"🔍 Analyzing: {query[:50]}...", total=None)
                    
                    # Make API request
                    response = await self._call_orchestrator(query, extracted_symbol)
                    
                    progress.update(task, description="✅ Analysis Complete")
            else:
                print(f"🔍 Analyzing: {query}")
                response = await self._call_orchestrator(query, extracted_symbol)
                print("✅ Analysis Complete")
            
            # Log the response
            processing_time = (datetime.now(timezone.utc) - start_time).total_seconds()
            self.verbose_logger.log_response(response, processing_time)
            
            # Display results
            self._display_results(response, processing_time)
            
        except Exception as e:
            self.verbose_logger.log_error(e, "process_query")
            if RICH_AVAILABLE:
                self.console.print(f"[red]❌ Error processing query: {e}[/]")
            else:
                print(f"❌ Error: {e}")
    
    async def _call_orchestrator(self, query: str, symbol: Optional[str] = None) -> Dict[str, Any]:
        """Call the LangGraph orchestrator API"""
        payload = {
            "query": query,
            "ticker": symbol,
            "user_id": f"cli_{self.session_id}",
            "session_id": self.session_id
        }
        
        self.verbose_logger.log_event("API_CALL_START", "Calling orchestrator API", payload)
        
        try:
            async with self.session.post(f"{self.base_url}/urisk/analyze", json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    self.verbose_logger.log_event("API_CALL_SUCCESS", "Orchestrator API call successful", {
                        "status": response.status,
                        "response_size": len(str(data))
                    })
                    return data
                else:
                    error_text = await response.text()
                    self.verbose_logger.log_event("API_CALL_ERROR", f"API error {response.status}", {
                        "status": response.status,
                        "error": error_text
                    })
                    return {"error": f"API error {response.status}: {error_text}"}
                    
        except Exception as e:
            self.verbose_logger.log_error(e, "api_call")
            return {"error": f"API call failed: {str(e)}"}
    
    def _display_results(self, response: Dict[str, Any], processing_time: float):
        """Display analysis results with enhanced formatting"""
        if "error" in response:
            if RICH_AVAILABLE:
                self.console.print(f"[red]❌ {response['error']}[/]")
            else:
                print(f"❌ {response['error']}")
            return
        
        if RICH_AVAILABLE:
            # Create layout
            layout = Layout()
            
            # Extract data from unified response format
            # Support both old natural_language/structured format and new direct format
            if "natural_language" in response:
                # Old format
                natural_lang = response.get("natural_language", {})
                structured = response.get("structured", {})
                headline = natural_lang.get("headline", "Analysis Complete")
                summary = natural_lang.get("summary", "No summary available")
                confidence = structured.get("overall_confidence", 0.0)
                agents = structured.get("agents", [])
                attribution = structured.get("attribution", {})
                contradictions = structured.get("contradictions", [])
            else:
                # New unified format
                headline = response.get("summary", "Analysis Complete")
                summary = response.get("analysis", "No analysis available")
                confidence = response.get("confidence_score", 0.0)
                agents = response.get("raw_agent_data", [])
                attribution = response.get("attribution", {})
                contradictions = response.get("contradictions", [])
            
            # Create main panel with enhanced content
            main_content = Text()
            main_content.append(f"{headline}\n\n", style="bold cyan")
            main_content.append(f"{summary}\n", style="white")
            main_content.append(f"\nConfidence: {confidence:.1%}\n", style="bold green" if confidence > 0.7 else "bold yellow")
            main_content.append(f"Processing Time: {processing_time:.2f}s", style="dim")
            
            main_panel = Panel(main_content, title="📊 Analysis Results", border_style="cyan")
            self.console.print(main_panel)
            
            # Key findings section (NEW)
            if "key_findings" in response and response["key_findings"]:
                self.console.print("\n[bold yellow]💡 Key Findings:[/bold yellow]")
                for i, finding in enumerate(response["key_findings"], 1):
                    self.console.print(f"  {i}. {finding}")
                self.console.print()
            
            # Attribution section (ENHANCED)
            if attribution:
                self.console.print("[bold magenta]🔍 Source Attribution:[/bold magenta]")
                for source, weight in attribution.items():
                    bar_length = int(weight * 20)  # Scale to 20 chars
                    bar = "█" * bar_length + "░" * (20 - bar_length)
                    self.console.print(f"  {source.title()}: [{weight:.1%}] {bar}")
                self.console.print()
            
            # Risk assessment section (NEW)
            if response.get("risk_assessment"):
                risk_panel = Panel(
                    response["risk_assessment"],
                    title="⚠️ Risk Assessment",
                    border_style="yellow"
                )
                self.console.print(risk_panel)
            
            # Contradictions section (NEW)
            if contradictions:
                self.console.print("[bold red]⚠️ Detected Contradictions:[/bold red]")
                for contradiction in contradictions:
                    self.console.print(f"  • {contradiction}")
                self.console.print()
            
            # Agent results table (ENHANCED with better layout)
            
            for agent in agents:
                agent_name = agent.get('agent_name', '').title()
                conf = agent.get('confidence', 0.0)
                finding = agent.get('key_finding', 'No findings available')
                metrics = agent.get('metrics', [])
                evidence = agent.get('evidence', [])
                
                # Create agent panel
                agent_content = Text()
                agent_content.append(f"{finding}\\n\\n", style="white")
                
                # Add metrics if available
                if metrics:
                    agent_content.append("📊 Key Metrics:\\n", style="bold blue")
                    for metric in metrics:
                        name = metric.get('name', '').replace('_', ' ').title()
                        value = metric.get('value', '')
                        unit = metric.get('unit', '')
                        
                        # Format value based on unit
                        if unit == '$':
                            formatted_value = f"${value:,.2f}" if isinstance(value, (int, float)) else f"${value}"
                        elif unit == '%':
                            formatted_value = f"{value:.2%}" if isinstance(value, (int, float)) else f"{value}%"
                        else:
                            formatted_value = f"{value} {unit}" if unit else str(value)
                        
                        agent_content.append(f"  • {name}: {formatted_value}\\n", style="green")
                
                # Add evidence if available
                if evidence:
                    agent_content.append("\\n🔍 Evidence:\\n", style="bold magenta")
                    for i, ev in enumerate(evidence[:3]):  # Show first 3 evidence items
                        source = ev.get('source', 'Unknown')
                        snippet = ev.get('snippet', '')
                        quality = ev.get('data_quality', '')
                        
                        agent_content.append(f"  • {source}: {snippet}", style="cyan")
                        if quality:
                            agent_content.append(f" [{quality}]", style="dim")
                        agent_content.append("\\n")
                
                # Confidence indicator
                conf_style = "bright_green" if conf > 0.8 else "yellow" if conf > 0.5 else "red"
                title_style = "green" if conf > 0.7 else "yellow"
                
                agent_panel = Panel(
                    agent_content, 
                    title=f"🤖 {agent_name} Agent (Confidence: {conf:.1%})",
                    border_style=title_style
                )
                self.console.print(agent_panel)
            
            # Query analysis summary
            query_analysis = structured.get("query_analysis", {})
            if query_analysis:
                summary_content = Text()
                symbol = query_analysis.get("symbol", "N/A")
                query_type = query_analysis.get("query_type", "general").replace("_", " ").title()
                agents_used = query_analysis.get("agents_used", [])
                
                summary_content.append(f"Symbol: {symbol} | ", style="cyan")
                summary_content.append(f"Query Type: {query_type} | ", style="blue")
                summary_content.append(f"Agents: {', '.join([a.title() for a in agents_used])}", style="magenta")
                
                summary_panel = Panel(summary_content, title="📈 Query Analysis", border_style="blue")
                self.console.print(summary_panel)
                
        else:
            # Enhanced simple text output for non-Rich terminals
            # Support both response formats
            if "natural_language" in response:
                natural_lang = response.get("natural_language", {})
                structured = response.get("structured", {})
                headline = natural_lang.get("headline", "Analysis Complete")
                confidence = structured.get("overall_confidence", 0)
                agents = structured.get("agents", [])
            else:
                headline = response.get("summary", "Analysis Complete")
                confidence = response.get("confidence_score", 0)
                agents = response.get("raw_agent_data", [])
            
            print(f"\n📊 {headline}")
            print(f"Confidence: {confidence:.1%} | Time: {processing_time:.2f}s\n")
            
            # Key findings
            if "key_findings" in response and response["key_findings"]:
                print("💡 Key Findings:")
                for i, finding in enumerate(response["key_findings"], 1):
                    print(f"  {i}. {finding}")
                print()
            
            # Attribution
            if "attribution" in response and response["attribution"]:
                print("🔍 Source Attribution:")
                for source, weight in response["attribution"].items():
                    print(f"  {source.title()}: {weight:.1%}")
                print()
            
            # Risk assessment
            if response.get("risk_assessment"):
                print(f"⚠️ Risk Assessment: {response['risk_assessment']}")
                print()
            
            # Contradictions
            if "contradictions" in response and response["contradictions"]:
                print("⚠️ Detected Contradictions:")
                for contradiction in response["contradictions"]:
                    print(f"  • {contradiction}")
                print()
            
            # Show detailed agent results
            agents = structured.get("agents", [])
            for agent in agents:
                agent_name = agent.get('agent_name', '').title()
                conf = agent.get('confidence', 0.0)
                finding = agent.get('key_finding', 'No findings available')
                metrics = agent.get('metrics', [])
                
                print(f"🤖 {agent_name} Agent ({conf:.1%}):")
                print(f"   {finding}")
                
                if metrics:
                    print("   📊 Metrics:")
                    for metric in metrics:
                        name = metric.get('name', '').replace('_', ' ').title()
                        value = metric.get('value', '')
                        unit = metric.get('unit', '')
                        
                        if unit == '$':
                            formatted_value = f"${value:,.2f}" if isinstance(value, (int, float)) else f"${value}"
                        else:
                            formatted_value = f"{value} {unit}" if unit else str(value)
                        
                        print(f"     • {name}: {formatted_value}")
                print()
    
    def _extract_symbol(self, text: str) -> Optional[str]:
        """Extract stock symbol from text"""
        import re
        
        # Look for stock symbols (2-5 uppercase letters)
        symbols = re.findall(r'\\b[A-Z]{1,5}\\b', text)
        
        # Common mappings
        text_lower = text.lower()
        symbol_map = {
            'apple': 'AAPL', 'nvidia': 'NVDA', 'tesla': 'TSLA',
            'microsoft': 'MSFT', 'google': 'GOOGL', 'amazon': 'AMZN',
            'meta': 'META', 'spy': 'SPY', 'qqq': 'QQQ'
        }
        
        for word, symbol in symbol_map.items():
            if word in text_lower:
                return symbol
        
        # Return first valid symbol
        if symbols and symbols[0] not in ['AND', 'THE', 'FOR', 'BUT']:
            return symbols[0]
        
        return None
    
    def show_help(self):
        """Show help information"""
        if RICH_AVAILABLE:
            help_text = Text()
            help_text.append("uRISK Commands:\\n\\n", style="bold cyan")
            help_text.append("Analysis Commands:\\n", style="bold")
            help_text.append("• explain NVDA drop           - Explain price movements\\n", style="green")
            help_text.append("• risk AAPL                   - Risk assessment\\n", style="green")  
            help_text.append("• flow TSLA options           - Options flow analysis\\n", style="green")
            help_text.append("• news MSFT sentiment         - News sentiment\\n", style="green")
            help_text.append("• scan SPY                    - Full multi-agent analysis\\n", style="green")
            help_text.append("• stream NVDA                 - Real-time streaming\\n", style="green")
            help_text.append("\\nUtility Commands:\\n", style="bold")
            help_text.append("• help                        - Show this help\\n", style="yellow")
            help_text.append("• clear                       - Clear conversation\\n", style="yellow")
            help_text.append("• status                      - Show session status\\n", style="yellow")
            help_text.append("• exit                        - End session\\n", style="red")
            
            panel = Panel(help_text, title="Help", border_style="blue")
            self.console.print(panel)
        else:
            print("\\nuRISK Commands:")
            print("• explain NVDA drop - Explain movements")
            print("• risk AAPL - Risk assessment")
            print("• flow TSLA - Options analysis")
            print("• help - Show help")
            print("• exit - End session\\n")

async def main():
    """Main CLI entry point with enhanced error handling"""
    # Parse arguments
    base_url = "http://localhost:8003"
    
    for i, arg in enumerate(sys.argv):
        if arg == '--server' and i + 1 < len(sys.argv):
            base_url = sys.argv[i + 1]
        elif arg == '--help':
            print("uRISK ChatBot CLI - Comprehensive Financial Intelligence")
            print("\\nUsage:")
            print("  python urisk_chatbot.py                 # Interactive mode")
            print("  python urisk_chatbot.py --server URL    # Custom server")
            return
    
    # Check if interactive mode is available
    if not sys.stdin.isatty():
        print("❌ Error: Non-interactive environment detected.")
        print("uRISK ChatBot requires an interactive terminal.")
        return
    
    # Start chatbot
    async with uRISKChatBot(base_url) as chatbot:
        await chatbot.run_interactive()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\\n👋 uRISK ChatBot terminated")
    except EOFError:
        print("\\n👋 uRISK ChatBot terminated (EOF)")
    except Exception as e:
        print(f"💥 Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
