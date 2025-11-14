"""
Output Formatter for uRISK CLI
Rich-based formatting for agent outputs with multiple display modes
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.tree import Tree
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.columns import Columns
from rich.rule import Rule
from rich.align import Align
from rich.layout import Layout
from rich.live import Live
import time

class OutputFormatter:
    """Rich-based output formatter for uRISK analysis results"""
    
    def __init__(self, console: Optional[Console] = None):
        """Initialize formatter with console
        
        Args:
            console: Rich console instance
        """
        self.console = console or Console()
        self.current_mode = 'rich'
        
    def format_agent_output(self, result: Dict[str, Any], mode: str = 'rich') -> str:
        """Format agent output based on specified mode
        
        Args:
            result: Agent output result
            mode: Output format mode ('rich', 'json', 'plain', 'summary')
            
        Returns:
            Formatted output string
        """
        if mode == 'json':
            return self._format_json(result)
        elif mode == 'plain':
            return self._format_plain(result)
        elif mode == 'summary':
            return self._format_summary(result)
        else:  # rich (default)
            return self._format_rich(result)
    
    def display_agent_output(self, result: Dict[str, Any], mode: str = 'rich'):
        """Display formatted agent output to console
        
        Args:
            result: Agent output result
            mode: Display mode
        """
        if mode == 'rich':
            self._display_rich(result)
        else:
            formatted = self.format_agent_output(result, mode)
            self.console.print(formatted)
    
    def display_loading(self, message: str = "Analyzing..."):
        """Display loading spinner with message
        
        Args:
            message: Loading message
        """
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self.console,
            transient=True
        ) as progress:
            progress.add_task(description=message, total=None)
            time.sleep(0.1)  # Brief display
    
    def display_session_info(self, session_data: Dict[str, Any]):
        """Display session information panel
        
        Args:
            session_data: Session metadata
        """
        panel = Panel(
            self._create_session_info_content(session_data),
            title="[bold cyan]Session Info",
            border_style="cyan",
            padding=(1, 2)
        )
        self.console.print(panel)
    
    def display_error(self, error_msg: str, details: Optional[str] = None):
        """Display error message with optional details
        
        Args:
            error_msg: Main error message
            details: Optional error details
        """
        content = f"[bold red]Error:[/bold red] {error_msg}"
        if details:
            content += f"\n\n[dim]{details}[/dim]"
        
        panel = Panel(
            content,
            title="[bold red]Error",
            border_style="red",
            padding=(1, 2)
        )
        self.console.print(panel)
    
    def display_help(self, commands: Dict[str, str]):
        """Display help information
        
        Args:
            commands: Dictionary of command -> description
        """
        table = Table(title="Available Commands", show_header=True, header_style="bold magenta")
        table.add_column("Command", style="cyan", no_wrap=True)
        table.add_column("Description", style="white")
        
        for cmd, desc in commands.items():
            table.add_row(cmd, desc)
        
        self.console.print(table)
    
    def _format_json(self, result: Dict[str, Any]) -> str:
        """Format result as pretty JSON"""
        return json.dumps(result, indent=2, default=str)
    
    def _format_plain(self, result: Dict[str, Any]) -> str:
        """Format result as plain text"""
        output = []
        
        # Header
        agent_type = result.get('agent_type', 'Unknown')
        timestamp = result.get('timestamp', datetime.now().isoformat())
        output.append(f"=== {agent_type} Analysis ===")
        output.append(f"Timestamp: {timestamp}")
        output.append("")
        
        # Summary
        if result.get('summary'):
            output.append("SUMMARY:")
            output.append(result['summary'])
            output.append("")
        
        # Key insights
        insights = result.get('insights', [])
        if insights:
            output.append("KEY INSIGHTS:")
            for i, insight in enumerate(insights, 1):
                output.append(f"{i}. {insight}")
            output.append("")
        
        # Evidence
        evidence = result.get('evidence', [])
        if evidence:
            output.append("EVIDENCE:")
            for item in evidence[:5]:  # Limit to top 5
                output.append(f"- {item}")
            output.append("")
        
        # Confidence and risk
        confidence = result.get('confidence', 0)
        risk_level = result.get('risk_level', 'unknown')
        output.append(f"Confidence: {confidence:.1%}")
        output.append(f"Risk Level: {risk_level.upper()}")
        
        return "\n".join(output)
    
    def _format_summary(self, result: Dict[str, Any]) -> str:
        """Format result as brief summary"""
        agent_type = result.get('agent_type', 'Unknown')
        summary = result.get('summary', 'No summary available')
        confidence = result.get('confidence', 0)
        
        return f"[{agent_type}] {summary[:100]}... (Confidence: {confidence:.1%})"
    
    def _format_rich(self, result: Dict[str, Any]) -> str:
        """Format result for Rich display (returns empty as we use _display_rich)"""
        return ""  # Rich display uses _display_rich method
    
    def _display_rich(self, result: Dict[str, Any]):
        """Display rich formatted output"""
        # Main panel with agent type and timestamp
        agent_type = result.get('agent_type', 'Unknown Agent')
        timestamp = result.get('timestamp', datetime.now().isoformat())
        
        # Header with agent info
        header_content = f"[bold]{agent_type}[/bold]\n"
        header_content += f"[dim]Analysis completed at {timestamp}[/dim]"
        
        header_panel = Panel(
            header_content,
            title=f"[bold green]uRISK Analysis",
            border_style="green",
            padding=(0, 2)
        )
        self.console.print(header_panel)
        
        # Summary section
        if result.get('summary'):
            summary_panel = Panel(
                result['summary'],
                title="[bold blue]Summary",
                border_style="blue",
                padding=(1, 2)
            )
            self.console.print(summary_panel)
        
        # Create layout for metrics and insights
        layout = Layout()
        layout.split_column(
            Layout(name="metrics", size=8),
            Layout(name="content")
        )
        
        # Metrics section
        metrics_table = self._create_metrics_table(result)
        layout["metrics"].update(Panel(metrics_table, title="[bold yellow]Metrics", border_style="yellow"))
        
        # Main content area
        content_layout = Layout()
        content_layout.split_row(
            Layout(name="insights"),
            Layout(name="evidence")
        )
        
        # Insights
        insights_content = self._create_insights_content(result)
        content_layout["insights"].update(Panel(insights_content, title="[bold magenta]Key Insights", border_style="magenta"))
        
        # Evidence
        evidence_content = self._create_evidence_content(result)
        content_layout["evidence"].update(Panel(evidence_content, title="[bold cyan]Evidence", border_style="cyan"))
        
        layout["content"].update(content_layout)
        
        self.console.print(layout)
        
        # Additional sections if available
        self._display_additional_sections(result)
    
    def _create_metrics_table(self, result: Dict[str, Any]) -> Table:
        """Create metrics table"""
        table = Table(show_header=False, box=None)
        table.add_column("Metric", style="bold")
        table.add_column("Value", style="green")
        
        # Core metrics
        confidence = result.get('confidence', 0)
        risk_level = result.get('risk_level', 'unknown')
        symbols = result.get('symbols', [])
        
        table.add_row("Confidence", f"{confidence:.1%}")
        table.add_row("Risk Level", risk_level.upper())
        
        if symbols:
            table.add_row("Symbols", ", ".join(symbols[:3]))
        
        # Agent-specific metrics
        metrics = result.get('metrics', {})
        for key, value in list(metrics.items())[:3]:  # Limit to 3 additional metrics
            if isinstance(value, (int, float)):
                if isinstance(value, float):
                    table.add_row(key.replace('_', ' ').title(), f"{value:.2f}")
                else:
                    table.add_row(key.replace('_', ' ').title(), str(value))
        
        return table
    
    def _create_insights_content(self, result: Dict[str, Any]) -> str:
        """Create insights content"""
        insights = result.get('insights', [])
        if not insights:
            return "[dim]No key insights available[/dim]"
        
        content = []
        for i, insight in enumerate(insights[:5], 1):  # Top 5 insights
            content.append(f"[bold]{i}.[/bold] {insight}")
        
        return "\n\n".join(content)
    
    def _create_evidence_content(self, result: Dict[str, Any]) -> str:
        """Create evidence content"""
        evidence = result.get('evidence', [])
        if not evidence:
            return "[dim]No evidence data available[/dim]"
        
        content = []
        for item in evidence[:5]:  # Top 5 evidence items
            # Handle different evidence formats
            if isinstance(item, dict):
                source = item.get('source', 'Unknown')
                text = item.get('text', str(item))
                content.append(f"[bold cyan]•[/bold cyan] [{source}] {text}")
            else:
                content.append(f"[bold cyan]•[/bold cyan] {str(item)}")
        
        return "\n\n".join(content)
    
    def _display_additional_sections(self, result: Dict[str, Any]):
        """Display additional sections like recommendations, alerts"""
        
        # Recommendations
        recommendations = result.get('recommendations', [])
        if recommendations:
            rec_content = []
            for rec in recommendations[:3]:
                rec_content.append(f"[bold green]→[/bold green] {rec}")
            
            rec_panel = Panel(
                "\n".join(rec_content),
                title="[bold green]Recommendations",
                border_style="green",
                padding=(1, 2)
            )
            self.console.print(rec_panel)
        
        # Alerts/Warnings
        alerts = result.get('alerts', [])
        if alerts:
            alert_content = []
            for alert in alerts:
                alert_content.append(f"[bold red]⚠[/bold red] {alert}")
            
            alert_panel = Panel(
                "\n".join(alert_content),
                title="[bold red]Alerts",
                border_style="red",
                padding=(1, 2)
            )
            self.console.print(alert_panel)
        
        # Add separator if we displayed additional sections
        if recommendations or alerts:
            self.console.print(Rule(style="dim"))
    
    def _create_session_info_content(self, session_data: Dict[str, Any]) -> str:
        """Create session info panel content"""
        content = []
        
        session_id = session_data.get('session_id', 'Unknown')
        query_count = session_data.get('query_count', 0)
        active_symbols = session_data.get('active_symbols', [])
        mode = session_data.get('mode', 'None')
        
        content.append(f"[bold]Session ID:[/bold] {session_id}")
        content.append(f"[bold]Queries:[/bold] {query_count}")
        content.append(f"[bold]Active Mode:[/bold] {mode}")
        
        if active_symbols:
            content.append(f"[bold]Symbols:[/bold] {', '.join(active_symbols[:5])}")
        
        return "\n".join(content)
