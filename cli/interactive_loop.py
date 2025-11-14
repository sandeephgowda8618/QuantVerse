"""
Interactive Loop for uRISK CLI
Main interactive loop with command parsing and agent orchestration
"""

import asyncio
import signal
import sys
from typing import Dict, Any, Optional, List, Callable
from rich.console import Console
from rich.prompt import Prompt, Confirm
from rich.panel import Panel
from rich.text import Text
from rich.columns import Columns

from .session_manager import SessionManager, SessionContext
from .output_formatter import OutputFormatter

class InteractiveLoop:
    """Main interactive loop for uRISK CLI"""
    
    def __init__(self, 
                 orchestrator_func: Callable,
                 console: Optional[Console] = None,
                 session_manager: Optional[SessionManager] = None,
                 output_formatter: Optional[OutputFormatter] = None):
        """Initialize interactive loop
        
        Args:
            orchestrator_func: Function to call for agent orchestration
            console: Rich console instance
            session_manager: Session manager instance
            output_formatter: Output formatter instance
        """
        self.console = console or Console()
        self.session_manager = session_manager or SessionManager()
        self.output_formatter = output_formatter or OutputFormatter(self.console)
        self.orchestrator_func = orchestrator_func
        
        self.running = False
        self.current_session: Optional[SessionContext] = None
        
        # Command registry
        self.commands = {
            'help': self._cmd_help,
            'h': self._cmd_help,
            '?': self._cmd_help,
            'quit': self._cmd_quit,
            'q': self._cmd_quit,
            'exit': self._cmd_quit,
            'session': self._cmd_session,
            'sessions': self._cmd_sessions,
            'load': self._cmd_load_session,
            'new': self._cmd_new_session,
            'mode': self._cmd_mode,
            'symbols': self._cmd_symbols,
            'prefs': self._cmd_preferences,
            'history': self._cmd_history,
            'clear': self._cmd_clear,
            'status': self._cmd_status
        }
        
        self.analysis_modes = [
            'market_data', 'news', 'social', 'options_flow', 
            'macro', 'risk', 'db_rag', 'auto'
        ]
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    async def start(self, auto_session: bool = True):
        """Start the interactive loop
        
        Args:
            auto_session: Whether to automatically create/load a session
        """
        self.running = True
        
        # Display welcome
        self._display_welcome()
        
        # Handle session
        if auto_session:
            await self._handle_initial_session()
        
        # Main loop
        try:
            while self.running:
                await self._process_input()
        except KeyboardInterrupt:
            pass
        finally:
            await self._cleanup()
    
    async def _handle_initial_session(self):
        """Handle initial session creation/loading"""
        sessions = self.session_manager.list_sessions()
        
        if sessions:
            self.console.print("\n[bold cyan]Recent Sessions:[/bold cyan]")
            for i, session in enumerate(sessions[:5], 1):
                last_activity = session['last_activity'][:19].replace('T', ' ')
                symbols = ', '.join(session['active_symbols'][:3]) if session['active_symbols'] else 'None'
                self.console.print(f"  {i}. {session['session_id']} - {last_activity} ({session['query_count']} queries) [{symbols}]")
            
            choice = Prompt.ask(
                "\n[bold]Load recent session, create new, or continue?[/bold]",
                choices=['1', '2', '3', '4', '5', 'new', 'n', 'continue', 'c'],
                default='new'
            )
            
            if choice in ['1', '2', '3', '4', '5']:
                session_id = sessions[int(choice) - 1]['session_id']
                self.current_session = self.session_manager.load_session(session_id)
                if self.current_session:
                    self.console.print(f"[green]Loaded session {session_id}[/green]")
                    self.output_formatter.display_session_info(self.current_session.to_dict())
            elif choice in ['new', 'n']:
                self.current_session = self.session_manager.create_new_session()
                self.console.print(f"[green]Created new session {self.current_session.session_id}[/green]")
        else:
            self.current_session = self.session_manager.create_new_session()
            self.console.print(f"[green]Created new session {self.current_session.session_id}[/green]")
    
    async def _process_input(self):
        """Process user input"""
        try:
            # Show prompt
            prompt_text = self._get_prompt_text()
            user_input = Prompt.ask(prompt_text).strip()
            
            if not user_input:
                return
            
            # Check for commands
            if user_input.startswith('/'):
                await self._handle_command(user_input[1:])
                return
            
            # Handle analysis query
            await self._handle_analysis_query(user_input)
            
        except KeyboardInterrupt:
            self.console.print("\n[yellow]Use /quit or /q to exit[/yellow]")
        except Exception as e:
            self.output_formatter.display_error(f"Input processing error: {str(e)}")
    
    async def _handle_command(self, command_line: str):
        """Handle command input
        
        Args:
            command_line: Command line without leading /
        """
        parts = command_line.split()
        if not parts:
            return
        
        cmd = parts[0].lower()
        args = parts[1:] if len(parts) > 1 else []
        
        if cmd in self.commands:
            try:
                await self.commands[cmd](args)
            except Exception as e:
                self.output_formatter.display_error(f"Command error: {str(e)}")
        else:
            self.output_formatter.display_error(f"Unknown command: {cmd}")
            await self._cmd_help([])
    
    async def _handle_analysis_query(self, query: str):
        """Handle analysis query
        
        Args:
            query: User query for analysis
        """
        if not self.current_session:
            self.output_formatter.display_error("No active session. Use /new to create one.")
            return
        
        try:
            # Show loading
            with self.console.status("[bold green]Analyzing..."):
                # Get context from session
                context = self.session_manager.get_context_for_query(query)
                
                # Call orchestrator
                result = await self.orchestrator_func(query, context)
            
            # Display result
            self.output_formatter.display_agent_output(result)
            
            # Add to session history
            mode = result.get('agent_type', 'unknown')
            self.session_manager.add_query_to_history(query, result, mode)
            
        except Exception as e:
            self.output_formatter.display_error(f"Analysis failed: {str(e)}")
    
    def _get_prompt_text(self) -> str:
        """Get formatted prompt text"""
        if self.current_session:
            session_id = self.current_session.session_id
            mode = self.current_session.active_mode or 'auto'
            return f"[bold cyan]uRISK[/bold cyan] [{session_id}|{mode}] → "
        else:
            return "[bold cyan]uRISK[/bold cyan] [no session] → "
    
    def _display_welcome(self):
        """Display welcome message"""
        welcome_text = Text()
        welcome_text.append("uRISK", style="bold cyan")
        welcome_text.append(" - Multi-Agent Financial Intelligence System\n", style="bold white")
        welcome_text.append("Type your query or use ", style="dim")
        welcome_text.append("/help", style="bold")
        welcome_text.append(" for commands", style="dim")
        
        panel = Panel(
            welcome_text,
            title="[bold green]Welcome to uRISK",
            border_style="green",
            padding=(1, 2)
        )
        self.console.print(panel)
    
    # Command implementations
    async def _cmd_help(self, args: List[str]):
        """Display help information"""
        commands = {
            "/help, /h, /?": "Show this help message",
            "/quit, /q, /exit": "Exit uRISK",
            "/session": "Show current session info",
            "/sessions": "List all sessions",
            "/load <id>": "Load a session by ID",
            "/new": "Create a new session",
            "/mode <mode>": "Set analysis mode (market_data, news, social, options_flow, macro, risk, db_rag, auto)",
            "/symbols <list>": "Set active symbols (e.g., /symbols AAPL MSFT)",
            "/prefs": "Show/edit preferences",
            "/history": "Show query history",
            "/clear": "Clear screen",
            "/status": "Show system status"
        }
        
        self.output_formatter.display_help(commands)
        
        self.console.print("\n[bold]Analysis Modes:[/bold]")
        mode_columns = []
        for mode in self.analysis_modes:
            mode_columns.append(f"[cyan]• {mode}[/cyan]")
        
        self.console.print(Columns(mode_columns, equal=True))
    
    async def _cmd_quit(self, args: List[str]):
        """Quit the application"""
        if Confirm.ask("[bold yellow]Are you sure you want to quit?[/bold yellow]"):
            self.running = False
    
    async def _cmd_session(self, args: List[str]):
        """Show current session info"""
        if not self.current_session:
            self.console.print("[yellow]No active session[/yellow]")
            return
        
        self.output_formatter.display_session_info(self.current_session.to_dict())
    
    async def _cmd_sessions(self, args: List[str]):
        """List all sessions"""
        sessions = self.session_manager.list_sessions()
        
        if not sessions:
            self.console.print("[yellow]No sessions found[/yellow]")
            return
        
        from rich.table import Table
        table = Table(title="Available Sessions", show_header=True, header_style="bold magenta")
        table.add_column("ID", style="cyan", no_wrap=True)
        table.add_column("Last Activity", style="white")
        table.add_column("Queries", style="green", justify="right")
        table.add_column("Mode", style="yellow")
        table.add_column("Symbols", style="blue")
        
        for session in sessions[:10]:  # Show top 10
            last_activity = session['last_activity'][:19].replace('T', ' ')
            symbols = ', '.join(session['active_symbols'][:3]) if session['active_symbols'] else '-'
            
            table.add_row(
                session['session_id'],
                last_activity,
                str(session['query_count']),
                session['mode'] or 'auto',
                symbols
            )
        
        self.console.print(table)
    
    async def _cmd_load_session(self, args: List[str]):
        """Load a session by ID"""
        if not args:
            self.console.print("[red]Usage: /load <session_id>[/red]")
            return
        
        session_id = args[0]
        session = self.session_manager.load_session(session_id)
        
        if session:
            self.current_session = session
            self.console.print(f"[green]Loaded session {session_id}[/green]")
            self.output_formatter.display_session_info(session.to_dict())
        else:
            self.console.print(f"[red]Session {session_id} not found[/red]")
    
    async def _cmd_new_session(self, args: List[str]):
        """Create a new session"""
        self.current_session = self.session_manager.create_new_session()
        self.console.print(f"[green]Created new session {self.current_session.session_id}[/green]")
    
    async def _cmd_mode(self, args: List[str]):
        """Set analysis mode"""
        if not args:
            current_mode = self.current_session.active_mode if self.current_session else 'auto'
            self.console.print(f"[cyan]Current mode: {current_mode}[/cyan]")
            self.console.print(f"[cyan]Available modes: {', '.join(self.analysis_modes)}[/cyan]")
            return
        
        mode = args[0].lower()
        if mode not in self.analysis_modes:
            self.console.print(f"[red]Invalid mode. Available: {', '.join(self.analysis_modes)}[/red]")
            return
        
        if self.current_session:
            self.current_session.active_mode = mode
            self.console.print(f"[green]Set analysis mode to: {mode}[/green]")
        else:
            self.console.print("[yellow]No active session[/yellow]")
    
    async def _cmd_symbols(self, args: List[str]):
        """Set active symbols"""
        if not self.current_session:
            self.console.print("[yellow]No active session[/yellow]")
            return
        
        if not args:
            symbols = self.current_session.active_symbols
            self.console.print(f"[cyan]Active symbols: {', '.join(symbols) if symbols else 'None'}[/cyan]")
            return
        
        # Validate and set symbols
        new_symbols = [s.upper() for s in args if s.isalpha() and len(s) <= 5]
        self.current_session.active_symbols = new_symbols
        self.console.print(f"[green]Set active symbols: {', '.join(new_symbols)}[/green]")
    
    async def _cmd_preferences(self, args: List[str]):
        """Show/edit preferences"""
        if not self.current_session:
            self.console.print("[yellow]No active session[/yellow]")
            return
        
        prefs = self.current_session.user_preferences
        
        from rich.table import Table
        table = Table(title="User Preferences", show_header=True, header_style="bold magenta")
        table.add_column("Setting", style="cyan", no_wrap=True)
        table.add_column("Value", style="white")
        
        for key, value in prefs.items():
            table.add_row(key, str(value))
        
        self.console.print(table)
    
    async def _cmd_history(self, args: List[str]):
        """Show query history"""
        if not self.current_session:
            self.console.print("[yellow]No active session[/yellow]")
            return
        
        history = self.current_session.query_history[-10:]  # Last 10 queries
        
        if not history:
            self.console.print("[yellow]No query history[/yellow]")
            return
        
        from rich.table import Table
        table = Table(title="Query History", show_header=True, header_style="bold magenta")
        table.add_column("Time", style="cyan", no_wrap=True)
        table.add_column("Query", style="white")
        table.add_column("Mode", style="yellow")
        table.add_column("Symbols", style="blue")
        
        for entry in history:
            timestamp = entry['timestamp'][:19].replace('T', ' ')
            query = entry['query'][:50] + '...' if len(entry['query']) > 50 else entry['query']
            mode = entry.get('mode', 'auto')
            symbols = ', '.join(entry.get('symbols_mentioned', []))
            
            table.add_row(timestamp, query, mode, symbols)
        
        self.console.print(table)
    
    async def _cmd_clear(self, args: List[str]):
        """Clear screen"""
        self.console.clear()
        self._display_welcome()
    
    async def _cmd_status(self, args: List[str]):
        """Show system status"""
        # This would show system health, API status, etc.
        status_info = {
            'Session': self.current_session.session_id if self.current_session else 'None',
            'Active Mode': self.current_session.active_mode if self.current_session else 'auto',
            'Total Sessions': len(self.session_manager.list_sessions()),
            'CLI Status': 'Running' if self.running else 'Stopped'
        }
        
        from rich.table import Table
        table = Table(title="System Status", show_header=True, header_style="bold magenta")
        table.add_column("Component", style="cyan", no_wrap=True)
        table.add_column("Status", style="green")
        
        for key, value in status_info.items():
            table.add_row(key, str(value))
        
        self.console.print(table)
    
    def _signal_handler(self, signum, frame):
        """Handle system signals"""
        self.console.print("\n[yellow]Shutting down gracefully...[/yellow]")
        self.running = False
    
    async def _cleanup(self):
        """Cleanup before exit"""
        if self.current_session and self.session_manager:
            # Save final session state
            self.session_manager._save_session()
        
        self.console.print("\n[green]Thanks for using uRISK![/green]")
