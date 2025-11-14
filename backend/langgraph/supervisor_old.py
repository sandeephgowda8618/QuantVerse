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
        # For now, use mock implementations
        # These will be replaced with real agent wrappers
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
            for i, result in enumerate(agent_results):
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
            agent_func = self.agents[agent_name]
            return await agent_func(state.symbol or "", state.query_text)
            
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
            if state.end_ts is None:
                state.end_ts = datetime.now(timezone.utc)
            if state.start_ts is None:
                state.start_ts = datetime.now(timezone.utc).replace(hour=9, minute=30, second=0, microsecond=0)
            
            state.agents_selected = agents_selected
            state.agent_outputs = []
            state.contradictions = []
            
            self.logger.info(f"Selected agents: {agents_selected}")
            
            return state
            
        except Exception as e:
            self.logger.error(f"Supervisor routing failed: {e}")
            state.error = f"Routing failed: {e}"
            return state
    
    def _normalize_inputs(self, state: OrchestratorState) -> OrchestratorState:
        """Normalize and clean inputs"""
        
        # Extract symbol from query if not provided
        if not state.symbol:
            symbol = self._extract_symbol(state.query_text)
            state.symbol = symbol if symbol else "SPY"  # Default fallback
        
        # Normalize symbol
        state.symbol = state.symbol.upper().strip()
        
        # Determine asset class
        if state.symbol in ['BTC', 'ETH', 'BTCUSD', 'ETHUSD']:
            state.asset_class = "crypto"
        elif state.symbol in ['EUR', 'GBP', 'JPY', 'EURUSD', 'GBPUSD']:
            state.asset_class = "forex"  
        else:
            state.asset_class = "equity"
        
        return state
    
    def _extract_symbol(self, query: str) -> Optional[str]:
        """Extract ticker symbol from query text"""
        import re
        
        # Common patterns: NVDA, $AAPL, TSLA, etc.
        patterns = [
            r'\b([A-Z]{1,5})\b',  # 1-5 uppercase letters
            r'\$([A-Z]{1,5})\b',  # Dollar sign prefix
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, query.upper())
            if matches:
                return matches[0]
        
        return None
    
    def _select_agents(self, query: str) -> List[str]:
        """Select agents based on query keywords"""
        query_lower = query.lower()
        selected = []
        
        # Check each agent's trigger words
        for agent, triggers in self.agent_triggers.items():
            if any(trigger in query_lower for trigger in triggers):
                selected.append(agent)
        
        # Default selections based on query type
        if 'explain' in query_lower and 'move' in query_lower:
            # Comprehensive analysis for move explanation
            selected.extend(['market', 'news', 'options', 'risk'])
        elif 'risk' in query_lower:
            selected.extend(['risk', 'market', 'news'])
        elif 'options' in query_lower or 'flow' in query_lower:
            selected.extend(['options', 'market'])
        elif 'macro' in query_lower or 'gap' in query_lower:
            selected.extend(['macro', 'market', 'news'])
        
        # Always include db_rag as knowledge base
        if 'db_rag' not in selected:
            selected.append('db_rag')
        
        # Remove duplicates while preserving order
        selected = list(dict.fromkeys(selected))
        
        # Ensure we have at least market + db_rag for any query
        if not selected or len(selected) == 1:
            selected = ['market', 'news', 'db_rag']
        
        return selected

class AgentExecutor:
    """
    Executes selected agents in parallel/sequence
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        
        # Import your existing modules  
        self._import_agents()
    
    def _import_agents(self):
        """Import existing RAG modules and create agent interfaces"""
        try:
            # Import existing modules
            from ..agents.base_rag_layer import BaseRAGLayer  
            from ..agents.dynamic_tools_layer import DynamicToolsLayer
            from ..agents.fusion_layer import FusionLayer
            
            # Import RAG modules
            from ..rag_engine.options_flow_rag.options_flow_retriever import OptionsFlowRetriever
            from ..rag_engine.market_move_explainer.move_explainer_retriever import MoveExplainerRetriever  
            from ..rag_engine.macro_driven_gap_forcast_mode.gap_forecast_retriever import GapForecastRetriever
            from ..rag_engine.core_risk_rag.risk_retriever import RiskRetriever
            
            self.base_rag = BaseRAGLayer()
            self.dynamic_tools = DynamicToolsLayer()
            self.fusion = FusionLayer()
            
            self.logger.info("Agent modules imported successfully")
            
        except Exception as e:
            self.logger.error(f"Failed to import agent modules: {e}")
            # Create mock agents for testing
            self._create_mock_agents()
    
    def _create_mock_agents(self):
        """Create mock agents for testing when real modules fail"""
        
        class MockAgent:
            async def analyze(self, *args, **kwargs):
                return {
                    'confidence': 0.7,
                    'answer': 'Mock analysis completed',
                    'evidence': []
                }
        
        self.base_rag = MockAgent()
        self.dynamic_tools = MockAgent()
        self.fusion = MockAgent()
        
        self.logger.info("Using mock agents for testing")
    
    async def execute_agents(self, state: OrchestratorState) -> OrchestratorState:
        """Execute all selected agents"""
        
        try:
            self.logger.info(f"Executing agents: {state.agents_selected}")
            
            # Execute agents in parallel for speed
            tasks = []
            for agent_name in state.agents_selected:
                task = self._execute_single_agent(agent_name, state)
                tasks.append(task)
            
            # Wait for all agents to complete  
            agent_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            agent_outputs = []
            for i, result in enumerate(agent_results):
                agent_name = state.agents_selected[i]
                
                if isinstance(result, Exception):
                    self.logger.error(f"Agent {agent_name} failed: {result}")
                    # Create error output
                    agent_output = AgentOutput(
                        agent_name=agent_name,
                        confidence=0.0,
                        key_finding=f"Agent failed: {str(result)[:100]}",
                        evidence=[{'error': str(result)}]
                    )
                else:
                    agent_output = self._normalize_agent_output(agent_name, result)
                
                agent_outputs.append(agent_output)
            
            state.agent_outputs = agent_outputs
            
            self.logger.info(f"Completed {len(agent_outputs)} agents")
            
            return state
            
        except Exception as e:
            self.logger.error(f"Agent execution failed: {e}")
            state.error = f"Agent execution failed: {e}"
            return state
    
    async def _execute_single_agent(self, agent_name: str, state: OrchestratorState) -> Dict[str, Any]:
        """Execute a single agent and return normalized result"""
        
        if agent_name == 'market':
            return await self._execute_market_agent(state)
        elif agent_name == 'news':
            return await self._execute_news_agent(state)  
        elif agent_name == 'social':
            return await self._execute_social_agent(state)
        elif agent_name == 'options':
            return await self._execute_options_agent(state)
        elif agent_name == 'macro':
            return await self._execute_macro_agent(state)
        elif agent_name == 'risk':
            return await self._execute_risk_agent(state)
        elif agent_name == 'db_rag':
            return await self._execute_db_rag_agent(state)
        else:
            raise ValueError(f"Unknown agent: {agent_name}")
    
    async def _execute_market_agent(self, state: OrchestratorState) -> Dict[str, Any]:
        """Execute market data agent using dynamic tools layer"""
        try:
            # Use existing dynamic tools layer
            async with self.dynamic_tools:
                context = await self.dynamic_tools.execute_dynamic_tools(
                    ticker=state.symbol,
                    query=state.query_text,
                    base_context={}
                )
            
            return {
                'confidence': context.get('tools_confidence', 0.5),
                'key_finding': f"Market analysis for {state.symbol}",
                'live_market': context.get('live_market', {}),
                'evidence': context.get('live_market', {})
            }
            
        except Exception as e:
            self.logger.error(f"Market agent failed: {e}")
            return self._create_error_result(f"Market agent error: {e}")
    
    async def _execute_risk_agent(self, state: OrchestratorState) -> Dict[str, Any]:
        """Execute risk agent using existing risk RAG module"""
        try:
            # Use existing base RAG layer for risk analysis
            result = await self.base_rag.execute_base_rag(
                query=f"What are the risk factors for {state.symbol}?",
                modules=['risk']
            )
            
            return result.get('db_insights', {}).get('risk', {
                'confidence': 0.5,
                'answer': f'Risk analysis for {state.symbol}',
                'evidence': []
            })
            
        except Exception as e:
            self.logger.error(f"Risk agent failed: {e}")
            return self._create_error_result(f"Risk agent error: {e}")
    
    async def _execute_options_agent(self, state: OrchestratorState) -> Dict[str, Any]:
        """Execute options flow agent"""
        try:
            result = await self.base_rag.execute_base_rag(
                query=f"Analyze options flow for {state.symbol}",
                modules=['options_flow']
            )
            
            return result.get('db_insights', {}).get('options_flow', {
                'confidence': 0.5,
                'insight': f'Options analysis for {state.symbol}',
                'evidence': []
            })
            
        except Exception as e:
            return self._create_error_result(f"Options agent error: {e}")
    
    async def _execute_news_agent(self, state: OrchestratorState) -> Dict[str, Any]:
        """Execute news agent using dynamic tools"""
        try:
            async with self.dynamic_tools:
                context = await self.dynamic_tools.execute_dynamic_tools(
                    ticker=state.symbol,
                    query=state.query_text,
                    base_context={}
                )
            
            return {
                'confidence': 0.6,
                'key_finding': f"News analysis for {state.symbol}",
                'live_news': context.get('live_news', {}),
                'evidence': context.get('live_news', {})
            }
            
        except Exception as e:
            return self._create_error_result(f"News agent error: {e}")
    
    async def _execute_social_agent(self, state: OrchestratorState) -> Dict[str, Any]:
        """Execute social sentiment agent"""
        try:
            async with self.dynamic_tools:
                context = await self.dynamic_tools.execute_dynamic_tools(
                    ticker=state.symbol,
                    query=state.query_text,
                    base_context={}
                )
            
            return {
                'confidence': 0.5,
                'key_finding': f"Social sentiment for {state.symbol}",
                'live_social': context.get('live_social', {}),
                'evidence': context.get('live_social', {})
            }
            
        except Exception as e:
            return self._create_error_result(f"Social agent error: {e}")
    
    async def _execute_macro_agent(self, state: OrchestratorState) -> Dict[str, Any]:
        """Execute macro/gap forecast agent"""
        try:
            result = await self.base_rag.execute_base_rag(
                query=f"Macro analysis for {state.symbol}",
                modules=['macro_gap']
            )
            
            return result.get('db_insights', {}).get('macro_gap', {
                'confidence': 0.5,
                'gap_prediction': f'Macro analysis for {state.symbol}',
                'evidence': []
            })
            
        except Exception as e:
            return self._create_error_result(f"Macro agent error: {e}")
    
    async def _execute_db_rag_agent(self, state: OrchestratorState) -> Dict[str, Any]:
        """Execute database RAG agent for general knowledge"""
        try:
            result = await self.base_rag.execute_base_rag(
                query=state.query_text,
                modules=['general']
            )
            
            return {
                'confidence': result.get('base_confidence', 0.5),
                'answer': f'Knowledge base analysis for {state.symbol}',
                'evidence': result.get('evidence_summary', {})
            }
            
        except Exception as e:
            return self._create_error_result(f"DB RAG agent error: {e}")
    
    def _create_error_result(self, error_msg: str) -> Dict[str, Any]:
        """Create standardized error result"""
        return {
            'confidence': 0.0,
            'key_finding': error_msg,
            'evidence': [],
            'error': error_msg
        }
    
    def _normalize_agent_output(self, agent_name: str, result: Dict[str, Any]) -> AgentOutput:
        """Normalize different agent outputs to standard format"""
        
        # Extract confidence
        confidence = result.get('confidence', 0.5)
        
        # Extract key finding based on agent type
        if agent_name == 'risk':
            key_finding = result.get('answer', f'Risk analysis for agent')
        elif agent_name == 'options':  
            key_finding = result.get('insight', f'Options analysis for agent')
        elif agent_name == 'macro':
            key_finding = result.get('gap_prediction', f'Macro analysis for agent')
        elif agent_name in ['market', 'news', 'social']:
            key_finding = result.get('key_finding', f'{agent_name} analysis completed')
        else:
            key_finding = result.get('answer', f'{agent_name} analysis completed')
        
        # Extract evidence
        evidence = result.get('evidence', [])
        if not isinstance(evidence, list):
            evidence = [evidence] if evidence else []
        
        # Create time window
        time_window = {
            'start': datetime.now(timezone.utc).isoformat(),
            'end': datetime.now(timezone.utc).isoformat()
        }
        
        # Extract metrics based on agent type  
        metrics = []
        if agent_name == 'market' and 'live_market' in result:
            market_data = result['live_market']
            metrics = [
                {'name': 'current_price', 'value': market_data.get('current_price', 0)},
                {'name': 'change_pct', 'value': market_data.get('change_pct', 0)},
                {'name': 'volume', 'value': market_data.get('volume', 0)}
            ]
        elif agent_name == 'news' and 'live_news' in result:
            news_data = result['live_news']  
            metrics = [
                {'name': 'sentiment_score', 'value': news_data.get('sentiment_score', 0.5)},
                {'name': 'article_count', 'value': news_data.get('total_articles', 0)}
            ]
        
        return AgentOutput(
            agent_name=agent_name,
            confidence=confidence,
            key_finding=key_finding[:200],  # Truncate long findings
            time_window=time_window,
            metrics=metrics,
            evidence=evidence
        )
