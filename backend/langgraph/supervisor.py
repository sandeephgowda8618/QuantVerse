"""
LangGraph Supervisor - uRISK Multi-Agent Orchestrator
Routes user queries to appropriate agents and manages state flow
"""

import logging
import re
from typing import Dict, List, Any, Optional
from datetime import datetime, timezone
import asyncio

# Import shared data classes from schema
from .schema import AgentOutput, OrchestratorState

logger = logging.getLogger(__name__)


class SupervisorNode:
    """
    LangGraph Supervisor Node - decides which agents to activate
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Agent activation rules
        self.agent_triggers = {
            'market': ['price', 'move', 'drop', 'spike', 'volume', 'candle'],
            'news': ['news', 'headline', 'report', 'announcement', 'earnings'],  
            'social': ['sentiment', 'reddit', 'social', 'buzz', 'twitter'],
            'options': ['options', 'flow', 'calls', 'puts', 'unusual', 'gamma'],
            'macro': ['fed', 'fomc', 'cpi', 'nfp', 'macro', 'gap', 'overnight'],
            'risk': ['risk', 'volatility', 'liquidity', 'regulatory', 'compliance'],
            'db_rag': []  # Always included as fallback
        }
    
    async def route_query(self, state: OrchestratorState) -> OrchestratorState:
        """
        Main routing logic - decides which agents to activate
        """
        try:
            self.logger.info(f"Supervisor routing query: {state.query_text}")
            
            # Normalize inputs
            state = self._normalize_inputs(state)
            
            # Select agents based on query analysis  
            agents_selected = self._select_agents(state.query_text)
            
            # Set time window if not provided
            if not state.start_ts:
                state.end_ts = datetime.now(timezone.utc)
                state.start_ts = datetime.now(timezone.utc)
            
            # Update state with selections
            state.agents_to_run = agents_selected
            
            self.logger.info(f"Selected agents: {agents_selected}")
            
            return state
            
        except Exception as e:
            self.logger.error(f"Supervisor routing failed: {e}")
            # For errors, we'll return state as is and let the orchestrator handle it
            return state
    
    def _normalize_inputs(self, state: OrchestratorState) -> OrchestratorState:
        """Normalize and extract symbol from query if not provided"""
        
        # Extract symbol from query if not provided
        if not state.symbol:
            extracted_symbol = self._extract_symbol(state.query_text)
            if extracted_symbol:
                state.symbol = extracted_symbol
        
        # Normalize symbol
        if state.symbol:
            state.symbol = state.symbol.upper().strip()
        
        # Clean query text
        state.query_text = state.query_text.strip()
        
        return state
    
    def _extract_symbol(self, query: str) -> Optional[str]:
        """Extract ticker symbol from query text"""
        
        # Common patterns for stock symbols in queries
        patterns = [
            r'\b([A-Z]{1,5})\b',  # 1-5 uppercase letters
            r'\$([A-Z]{1,5})\b',  # $SYMBOL format
            r'\b([A-Z]{1,5})\s+(?:stock|shares?|equity)\b',  # SYMBOL stock/shares
        ]
        
        words = query.upper().split()
        
        # Check for known symbols first
        known_symbols = ['AAPL', 'GOOGL', 'MSFT', 'TSLA', 'NVDA', 'AMD', 'META', 'AMZN', 'SPY', 'QQQ']
        for word in words:
            clean_word = word.strip('$()[].,!?')
            if clean_word in known_symbols:
                return clean_word
        
        # Try pattern matching
        for pattern in patterns:
            matches = re.findall(pattern, query.upper())
            if matches:
                return matches[0]
        
        return None
    
    def _select_agents(self, query: str) -> List[str]:
        """Select appropriate agents based on query content"""
        
        query_lower = query.lower()
        selected_agents = set()
        
        # Check each agent's triggers
        for agent, triggers in self.agent_triggers.items():
            for trigger in triggers:
                if trigger in query_lower:
                    selected_agents.add(agent)
                    break
        
        # Always include db_rag as fallback
        selected_agents.add('db_rag')
        
        # Add market agent for price/movement queries
        price_keywords = ['price', 'move', 'drop', 'rise', 'up', 'down', 'percent', '%']
        if any(keyword in query_lower for keyword in price_keywords):
            selected_agents.add('market')
        
        # Default minimum agents if none selected
        if len(selected_agents) <= 1:  # Only db_rag
            selected_agents.update(['market', 'news'])
        
        return list(selected_agents)


class AgentExecutor:
    """
    Executes selected agents and collects their outputs
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Initialize agent implementations
        self._init_agents()
    
    def _init_agents(self):
        """Initialize agent connections"""
        try:
            from ..agents.unified_agent import AgentFactory
            
            # Create real agent instances
            self.agents = {}
            for agent_name in AgentFactory.get_available_agents():
                try:
                    self.agents[agent_name] = AgentFactory.create_agent(agent_name)
                    self.logger.info(f"Initialized {agent_name} agent")
                except Exception as e:
                    self.logger.error(f"Failed to initialize {agent_name} agent: {e}")
                    # Fall back to mock for this agent
                    self.agents[agent_name] = getattr(self, f'_mock_{agent_name}_agent')
            
        except ImportError as e:
            self.logger.warning(f"Could not import AgentFactory, using mocks: {e}")
            # Fallback to mock implementations
            self.agents = {
                'market': self._mock_market_agent,
                'news': self._mock_news_agent,
                'social': self._mock_social_agent,
                'options': self._mock_options_agent,
                'macro': self._mock_macro_agent,
                'risk': self._mock_risk_agent,
                'db_rag': self._mock_db_rag_agent,
            }
    
    async def execute_agents(self, state: OrchestratorState) -> OrchestratorState:
        """Execute all selected agents in parallel"""
        
        if not state.agents_to_run:
            self.logger.warning("No agents selected for execution")
            return state
        
        try:
            self.logger.info(f"Executing agents: {state.agents_to_run}")
            
            # Execute agents in parallel
            tasks = []
            for agent_name in state.agents_to_run:
                if agent_name in self.agents:
                    task = self._execute_single_agent(agent_name, state)
                    tasks.append(task)
            
            # Wait for all agents to complete
            agent_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Convert successful outputs to dict format
            agent_outputs = []
            for result in agent_results:
                if isinstance(result, AgentOutput):
                    agent_outputs.append({
                        'agent_name': result.agent_name,
                        'confidence': result.confidence,
                        'key_finding': result.key_finding,
                        'time_window': result.time_window,
                        'metrics': result.metrics,
                        'evidence': result.evidence
                    })
                else:
                    self.logger.error(f"Agent execution failed: {result}")
            
            state.agent_outputs = agent_outputs
            
            if not agent_outputs:
                self.logger.warning("All agent executions failed")
            
            return state
            
        except Exception as e:
            self.logger.error(f"Agent execution failed: {e}")
            return state
    
    async def _execute_single_agent(self, agent_name: str, state: OrchestratorState) -> AgentOutput:
        """Execute a single agent"""
        
        try:
            agent = self.agents[agent_name]
            
            # Check if it's a unified agent instance or mock function
            if hasattr(agent, 'run') and callable(getattr(agent, 'run', None)):
                # Unified agent instance
                return await agent.run(
                    symbol=state.symbol or "",
                    query=state.query_text,
                    start_time=state.start_ts,
                    end_time=state.end_ts
                )
            elif callable(agent):
                # Mock function
                return await agent(state.symbol or "", state.query_text)
            else:
                raise ValueError(f"Invalid agent type for {agent_name}")
            
        except Exception as e:
            self.logger.error(f"Agent {agent_name} failed: {e}")
            return AgentOutput(
                agent_name=agent_name,
                confidence=0.0,
                key_finding=f"Agent execution failed: {str(e)}"
            )
    
    # Mock agent implementations (to be replaced with real agents)
    
    async def _mock_market_agent(self, symbol: str, query: str) -> AgentOutput:
        """Mock market data agent"""
        return AgentOutput(
            agent_name="market",
            confidence=0.75,
            key_finding=f"Market analysis for {symbol}: Mock data indicates normal trading patterns",
            metrics=[{"price_change": "2.5%", "volume": "above_average"}],
            evidence=[{"source": "market_data", "snippet": f"Current {symbol} price movement analysis"}]
        )
    
    async def _mock_news_agent(self, symbol: str, query: str) -> AgentOutput:
        """Mock news agent"""  
        return AgentOutput(
            agent_name="news",
            confidence=0.60,
            key_finding=f"News analysis for {symbol}: Recent headlines suggest mixed sentiment",
            evidence=[{"source": "news_api", "snippet": f"Latest {symbol} news coverage"}]
        )
    
    async def _mock_social_agent(self, symbol: str, query: str) -> AgentOutput:
        """Mock social sentiment agent"""
        return AgentOutput(
            agent_name="social", 
            confidence=0.55,
            key_finding=f"Social sentiment for {symbol}: Moderate bullish sentiment detected",
            evidence=[{"source": "social_media", "snippet": f"Social sentiment analysis for {symbol}"}]
        )
    
    async def _mock_options_agent(self, symbol: str, query: str) -> AgentOutput:
        """Mock options flow agent"""
        return AgentOutput(
            agent_name="options",
            confidence=0.70,
            key_finding=f"Options analysis for {symbol}: Call flow exceeds put flow",
            evidence=[{"source": "options_data", "snippet": f"Options flow analysis for {symbol}"}]
        )
    
    async def _mock_macro_agent(self, symbol: str, query: str) -> AgentOutput:
        """Mock macro analysis agent"""
        return AgentOutput(
            agent_name="macro",
            confidence=0.65,
            key_finding=f"Macro analysis: Current economic conditions moderately support {symbol}",
            evidence=[{"source": "macro_data", "snippet": "Economic indicators and market conditions"}]
        )
    
    async def _mock_risk_agent(self, symbol: str, query: str) -> AgentOutput:
        """Mock risk assessment agent"""
        return AgentOutput(
            agent_name="risk",
            confidence=0.80,
            key_finding=f"Risk assessment for {symbol}: Moderate risk level, within normal parameters",
            evidence=[{"source": "risk_model", "snippet": f"Risk metrics and analysis for {symbol}"}]
        )
    
    async def _mock_db_rag_agent(self, symbol: str, query: str) -> AgentOutput:
        """Mock database RAG agent"""
        return AgentOutput(
            agent_name="db_rag",
            confidence=0.70,
            key_finding=f"Database analysis for {symbol}: Historical patterns suggest continuation of trend",
            evidence=[{"source": "vector_db", "snippet": f"Historical analysis and patterns for {symbol}"}]
        )
