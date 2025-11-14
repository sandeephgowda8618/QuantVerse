"""
Stage 2: Dynamic Tools Layer - Real-Time Market Intelligence
This stage fetches live data to augment DB-powered RAG responses
"""

import logging
import asyncio
import aiohttp
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

class DynamicToolsLayer:
    """
    Stage 2: Real-time market data tools
    Fetches live market intelligence after DB RAG is complete
    """
    
    def __init__(self):
        self.session = None
        
        # API Keys and endpoints (from existing config)
        self.endpoints = {
            'tiingo': 'https://api.tiingo.com',
            'finnhub': 'https://finnhub.io/api/v1',
            'polygon': 'https://api.polygon.io',
            'twelvedata': 'https://api.twelvedata.com',
            'yahoo': 'https://query1.finance.yahoo.com/v8/finance/chart',
            'fred': 'https://api.stlouisfed.org/fred',
            'reddit': 'https://www.reddit.com/r',
        }
        
        logger.info("DynamicToolsLayer initialized")
    
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    async def execute_dynamic_tools(self, ticker: str, query: str, 
                                   base_context: Dict[str, Any]) -> Dict[str, Any]:
        """
<<<<<<< HEAD
        Execute all dynamic tools to create DynamicContext
=======
        Execute all dynamic tools to create DynamicContext with internal systems:
        - Tool Activation Rules
        - Time-Synchronization 
        - Evidence Ranking
        - Contradiction Detection
        - Fallback Logic
>>>>>>> 47105f3 (Rag_implimentation)
        
        Returns:
            DynamicContext with live market intelligence
        """
<<<<<<< HEAD
        try:
            if not self.session:
                await self.__aenter__()
=======
        # Ensure session is properly initialized
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession()
        
        try:
            # Apply tool activation rules based on query/context analysis
            tool_activation = self._apply_tool_activation_rules(query, base_context)
>>>>>>> 47105f3 (Rag_implimentation)
            
            dynamic_context = {
                'ticker': ticker,
                'query': query,
<<<<<<< HEAD
                'timestamp': datetime.now().isoformat(),
                'live_market': {},
                'live_news': {},
                'live_social': {},
                'live_options': {},
                'live_macro': {},
                'tools_confidence': 0.0,
                'tools_executed': []
            }
            
            # Execute all tools in parallel for speed
            tasks = [
                self._fetch_market_data(ticker),
                self._fetch_news_data(ticker, query),
                self._fetch_social_sentiment(ticker, query),
                self._fetch_options_flow(ticker),
                self._fetch_macro_events(ticker)
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            if not isinstance(results[0], Exception):
                dynamic_context['live_market'] = results[0]
                dynamic_context['tools_executed'].append('market_data')
            
            if not isinstance(results[1], Exception):
                dynamic_context['live_news'] = results[1] 
                dynamic_context['tools_executed'].append('news')
            
            if not isinstance(results[2], Exception):
                dynamic_context['live_social'] = results[2]
                dynamic_context['tools_executed'].append('social')
                
            if not isinstance(results[3], Exception):
                dynamic_context['live_options'] = results[3]
                dynamic_context['tools_executed'].append('options')
                
            if not isinstance(results[4], Exception):
                dynamic_context['live_macro'] = results[4]
                dynamic_context['tools_executed'].append('macro')
            
            # Calculate tools confidence
            successful_tools = len(dynamic_context['tools_executed'])
            total_tools = 5
            dynamic_context['tools_confidence'] = successful_tools / total_tools
            
            logger.info(f"Dynamic tools completed. Success: {successful_tools}/{total_tools}, Confidence: {dynamic_context['tools_confidence']:.2f}")
            
            return dynamic_context
            
        except Exception as e:
            logger.error(f"Dynamic tools execution failed: {e}")
            return {
                'ticker': ticker,
                'query': query,
                'timestamp': datetime.now().isoformat(),
=======
                'timestamp': datetime.now(timezone.utc).isoformat(),  # UTC timestamp
                'tool_activation': tool_activation,
>>>>>>> 47105f3 (Rag_implimentation)
                'live_market': {},
                'live_news': {},
                'live_social': {},
                'live_options': {},
                'live_macro': {},
                'tools_confidence': 0.0,
                'tools_executed': [],
<<<<<<< HEAD
                'error': str(e)
            }
=======
                'evidence_ranking': {},
                'contradictions_detected': [],
                'fallback_used': []
            }
            
            # Conditional tool execution based on activation rules
            tasks = []
            
            # Market data - ALWAYS execute (core requirement)
            if tool_activation.get('market_triggered', False):
                tasks.append(('market_data', self._fetch_market_data_with_fallback(ticker)))
            else:
                tasks.append(('market_data', self._create_empty_result('market_data', 'Not activated')))
            
            # News - execute if triggered by query relevance or DB context
            if tool_activation.get('news_triggered', False):
                tasks.append(('news', self._fetch_news_data_with_fallback(ticker, query)))
            else:
                tasks.append(('news', self._create_empty_result('news', 'Not triggered by query context')))
            
            # Social - execute if social keywords detected or high sentiment variance in DB
            if tool_activation.get('social_triggered', False):
                tasks.append(('social', self._fetch_social_sentiment_with_fallback(ticker, query)))
            else:
                tasks.append(('social', self._create_empty_result('social', 'Not triggered by query context')))
                
            # Options - execute if options keywords or unusual volume triggers
            if tool_activation.get('options_triggered', False):
                tasks.append(('options', self._fetch_options_flow_with_fallback(ticker)))
            else:
                tasks.append(('options', self._create_empty_result('options', 'Not triggered by query context')))
                
            # Macro - execute if macro keywords or scheduled events
            if tool_activation.get('macro_triggered', False):
                tasks.append(('macro', self._fetch_macro_events_with_fallback(ticker)))
            else:
                tasks.append(('macro', self._create_empty_result('macro', 'Not triggered by query context')))
            
            # Execute tasks sequentially to avoid session conflicts
            results = []
            for task_name, task_coro_or_dict in tasks:
                try:
                    # Check if it's a coroutine or already a result
                    if asyncio.iscoroutine(task_coro_or_dict):
                        result = await task_coro_or_dict
                    else:
                        # It's already a result dictionary
                        result = task_coro_or_dict
                    results.append((task_name, result))
                except Exception as e:
                    logger.error(f"Task {task_name} failed: {e}")
                    results.append((task_name, {'error': str(e)}))
            
            # Process results with time synchronization and ranking
            processed_results = self._process_results_with_internal_systems(results, tool_activation)
            
            dynamic_context.update(processed_results)
            
            logger.info(f"Dynamic tools completed with internal systems. Tools executed: {dynamic_context['tools_executed']}")
            
            return dynamic_context
            
        except Exception as e:
            logger.error(f"Dynamic tools execution failed: {e}")
            return self._create_error_dynamic_context(ticker, query, str(e))
>>>>>>> 47105f3 (Rag_implimentation)
    
    async def _fetch_market_data(self, ticker: str) -> Dict[str, Any]:
        """Market Data Tool - Real-time prices and volume"""
        try:
            # Yahoo Finance for quick real-time data
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
            params = {
                'interval': '1m',
                'range': '1d',
                'includePrePost': 'true'
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    chart = data.get('chart', {}).get('result', [{}])[0]
                    meta = chart.get('meta', {})
                    
                    return {
                        'current_price': meta.get('regularMarketPrice'),
                        'previous_close': meta.get('previousClose'),
                        'change_pct': ((meta.get('regularMarketPrice', 0) - meta.get('previousClose', 1)) / meta.get('previousClose', 1)) * 100,
                        'volume': meta.get('regularMarketVolume'),
                        'market_state': meta.get('marketState'),
                        'day_high': meta.get('regularMarketDayHigh'),
                        'day_low': meta.get('regularMarketDayLow'),
                        'source': 'yahoo_finance',
                        'timestamp': datetime.now().isoformat()
                    }
                else:
                    return {'error': f'Market data fetch failed: {response.status}'}
                    
        except Exception as e:
            logger.error(f"Market data fetch failed for {ticker}: {e}")
            return {'error': str(e)}
    
    async def _fetch_news_data(self, ticker: str, query: str) -> Dict[str, Any]:
        """News Tool - Recent headlines and sentiment"""
        try:
            # Simple RSS-based news (can be enhanced with API keys)
            news_items = []
            
            # Simulate news fetch (replace with actual RSS/API calls)
            current_time = datetime.now()
            
            # Mock news data for demonstration
            mock_news = [
                {
                    'headline': f'{ticker} shows strong performance amid market volatility',
                    'sentiment': 'positive',
                    'source': 'MarketWatch',
                    'published': (current_time - timedelta(hours=2)).isoformat(),
                    'relevance': 0.85
                },
                {
                    'headline': f'Analysts upgrade {ticker} price target following earnings',
                    'sentiment': 'positive', 
                    'source': 'Reuters',
                    'published': (current_time - timedelta(hours=4)).isoformat(),
                    'relevance': 0.78
                }
            ]
            
            return {
                'headlines': mock_news,
                'sentiment_score': 0.7,  # Aggregate sentiment
                'total_articles': len(mock_news),
                'sources': list(set([item['source'] for item in mock_news])),
                'source': 'news_aggregator',
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"News fetch failed for {ticker}: {e}")
            return {'error': str(e)}
    
    async def _fetch_social_sentiment(self, ticker: str, query: str) -> Dict[str, Any]:
        """Social Tool - Reddit sentiment and volume"""
        try:
            # Mock social sentiment data
            return {
                'reddit_mentions': 150,
                'sentiment_score': 0.6,
                'trending_topics': ['earnings', 'ai', 'growth'],
                'volume_spike': False,
                'bullish_posts': 65,
                'bearish_posts': 35,
                'source': 'reddit_analysis',
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Social sentiment fetch failed for {ticker}: {e}")
            return {'error': str(e)}
    
    async def _fetch_options_flow(self, ticker: str) -> Dict[str, Any]:
        """Options Tool - Real-time unusual activity"""
        try:
            # Mock options flow data
            return {
                'unusual_activity': True,
                'call_put_ratio': 1.8,
                'volume_spike': '+45%',
                'iv_percentile': 0.75,
                'large_trades': [
                    {'type': 'call', 'strike': '150', 'volume': 5000, 'expiry': '2025-12-20'},
                    {'type': 'put', 'strike': '140', 'volume': 3000, 'expiry': '2025-12-20'}
                ],
                'source': 'options_scanner',
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Options flow fetch failed for {ticker}: {e}")
            return {'error': str(e)}
    
    async def _fetch_macro_events(self, ticker: str) -> Dict[str, Any]:
        """Macro Tool - Upcoming events and FOMC calendar"""
        try:
            # Mock macro events data
            upcoming_events = [
                {
                    'event': 'FOMC Meeting Minutes',
                    'date': '2025-11-20',
                    'impact': 'high',
                    'category': 'monetary_policy'
                },
                {
                    'event': 'GDP Report',
                    'date': '2025-11-22',
                    'impact': 'medium',
                    'category': 'economic_data'
                }
            ]
            
            return {
                'upcoming_events': upcoming_events,
                'fed_funds_rate': 5.25,
                'economic_indicators': {
                    'inflation': 2.4,
                    'unemployment': 3.8,
                    'gdp_growth': 2.1
                },
                'source': 'macro_calendar',
                'timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Macro events fetch failed for {ticker}: {e}")
            return {'error': str(e)}
<<<<<<< HEAD
=======
    
    def _apply_tool_activation_rules(self, query: str, base_context: Dict[str, Any]) -> Dict[str, bool]:
        """
        INTERNAL SYSTEM: Tool Activation Rules
        Determines which tools should be activated based on strict criteria
        """
        query_lower = query.lower()
        db_modules = base_context.get('modules_executed', [])
        
        # Market data - ALWAYS activated (core requirement)
        activation = {'market_triggered': True}
        
        # News activation rules
        news_triggers = [
            'news', 'headline', 'earnings', 'announcement', 'report', 'conference',
            'guidance', 'acquisition', 'merger', 'partnership', 'lawsuit', 'regulatory',
            'fda', 'approval', 'results', 'beat', 'miss', 'outlook'
        ]
        activation['news_triggered'] = (
            any(trigger in query_lower for trigger in news_triggers) or
            'move_explainer' in db_modules  # News relevant for explaining moves
        )
        
        # Social activation rules  
        social_triggers = [
            'social', 'sentiment', 'reddit', 'twitter', 'buzz', 'mentions',
            'bullish', 'bearish', 'hype', 'discussion', 'retail', 'wsb',
            'meme', 'trending', 'viral'
        ]
        activation['social_triggered'] = any(trigger in query_lower for trigger in social_triggers)
        
        # Options activation rules
        options_triggers = [
            'options', 'calls', 'puts', 'flow', 'unusual', 'activity', 'volume',
            'iv', 'implied', 'volatility', 'whale', 'institutional', 'gamma',
            'delta', 'theta', 'vega', 'squeeze', 'expiry', 'strike'
        ]
        activation['options_triggered'] = (
            any(trigger in query_lower for trigger in options_triggers) or
            'options' in db_modules  # Options module was activated in DB
        )
        
        # Macro activation rules
        macro_triggers = [
            'macro', 'fed', 'fomc', 'federal', 'reserve', 'interest', 'rates',
            'inflation', 'cpi', 'ppi', 'gdp', 'unemployment', 'jobs', 'economic',
            'gap', 'premarket', 'aftermarket', 'overnight', 'futures', 'bonds',
            'treasury', 'yield', 'curve', 'recession', 'policy', 'tapering'
        ]
        activation['macro_triggered'] = (
            any(trigger in query_lower for trigger in macro_triggers) or
            'macro_gap' in db_modules  # Macro module was activated in DB
        )
        
        logger.info(f"Tool activation rules applied: {activation}")
        return activation
    
    async def _fetch_market_data_with_fallback(self, ticker: str) -> Dict[str, Any]:
        """Market data with fallback logic"""
        try:
            # Primary: Yahoo Finance
            result = await self._fetch_market_data(ticker)
            if not result.get('error'):
                result['source'] = 'yahoo_finance_primary'
                return result
        except Exception as e:
            logger.warning(f"Primary market data failed: {e}")
        
        try:
            # Fallback: Alternative API or cached data
            # For now, return mock data with fallback flag
            result = {
                'current_price': 150.0,  # Mock fallback
                'previous_close': 148.5,
                'change_pct': 1.01,
                'volume': 1000000,
                'market_state': 'REGULAR',
                'day_high': 152.0,
                'day_low': 147.0,
                'source': 'fallback_service',
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'fallback_used': True
            }
            return result
        except Exception as e:
            logger.error(f"Market data fallback failed: {e}")
            return {'error': str(e), 'fallback_failed': True}
    
    async def _fetch_news_data_with_fallback(self, ticker: str, query: str) -> Dict[str, Any]:
        """News data with fallback logic"""
        try:
            result = await self._fetch_news_data(ticker, query)
            if not result.get('error'):
                result['source'] = 'news_primary'
                return result
        except Exception as e:
            logger.warning(f"Primary news data failed: {e}")
        
        # Fallback to cached or simplified news
        return {
            'headlines': [],
            'sentiment_score': 0.5,
            'total_articles': 0,
            'sources': [],
            'source': 'news_fallback',
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'fallback_used': True
        }
    
    async def _fetch_social_sentiment_with_fallback(self, ticker: str, query: str) -> Dict[str, Any]:
        """Social sentiment with fallback logic"""
        try:
            result = await self._fetch_social_sentiment(ticker, query)
            if not result.get('error'):
                result['source'] = 'social_primary'
                return result
        except Exception as e:
            logger.warning(f"Primary social data failed: {e}")
        
        return {
            'reddit_mentions': 0,
            'sentiment_score': 0.5,
            'trending_topics': [],
            'volume_spike': False,
            'source': 'social_fallback',
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'fallback_used': True
        }
    
    async def _fetch_options_flow_with_fallback(self, ticker: str) -> Dict[str, Any]:
        """Options flow with fallback logic"""
        try:
            result = await self._fetch_options_flow(ticker)
            if not result.get('error'):
                result['source'] = 'options_primary'
                return result
        except Exception as e:
            logger.warning(f"Primary options data failed: {e}")
        
        return {
            'unusual_activity': False,
            'call_put_ratio': 1.0,
            'volume_spike': 'No data',
            'iv_percentile': 0.5,
            'large_trades': [],
            'source': 'options_fallback',
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'fallback_used': True
        }
    
    async def _fetch_macro_events_with_fallback(self, ticker: str) -> Dict[str, Any]:
        """Macro events with fallback logic"""
        try:
            result = await self._fetch_macro_events(ticker)
            if not result.get('error'):
                result['source'] = 'macro_primary'
                return result
        except Exception as e:
            logger.warning(f"Primary macro data failed: {e}")
        
        return {
            'upcoming_events': [],
            'fed_funds_rate': 5.25,  # Static fallback
            'economic_indicators': {},
            'source': 'macro_fallback',
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'fallback_used': True
        }
    
    def _create_empty_result(self, tool_name: str, reason: str) -> Dict[str, Any]:
        """Create empty result for non-activated tools"""
        return {
            'tool': tool_name,
            'activated': False,
            'reason': reason,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
    
    def _process_results_with_internal_systems(self, results: List, tool_activation: Dict[str, bool]) -> Dict[str, Any]:
        """
        INTERNAL SYSTEM: Process results with time-sync, ranking, contradiction detection
        """
        processed = {
            'live_market': {},
            'live_news': {},
            'live_social': {},
            'live_options': {},
            'live_macro': {},
            'tools_executed': [],
            'tools_confidence': 0.0,
            'evidence_ranking': {},
            'contradictions_detected': [],
            'fallback_used': []
        }
        
        # Time synchronization window (±30 minutes for real-time relevance)
        current_time = datetime.now(timezone.utc)
        time_window = timedelta(minutes=30)
        
        tool_names = ['market_data', 'news', 'social', 'options', 'macro']
        activation_keys = ['market_triggered', 'news_triggered', 'social_triggered', 'options_triggered', 'macro_triggered']
        context_keys = ['live_market', 'live_news', 'live_social', 'live_options', 'live_macro']
        
        successful_tools = 0
        total_activated_tools = sum(1 for triggered in tool_activation.values() if triggered)
        
        for i, (task_name, result) in enumerate(results):
            if i < len(context_keys):
                context_key = context_keys[i]
            else:
                continue
            
            activation_key = activation_keys[i] if i < len(activation_keys) else None
            
            if activation_key and not tool_activation.get(activation_key, False):
                # Tool not activated
                processed[context_key] = result  # Empty result
                continue
            
            if isinstance(result, Exception) or (isinstance(result, dict) and result.get('error')):
                logger.error(f"{task_name} failed: {result}")
                processed[context_key] = result if isinstance(result, dict) else {'error': str(result)}
                continue
            
            # Time synchronization check
            if self._is_data_time_synchronized(result, current_time, time_window):
                processed[context_key] = result
                processed['tools_executed'].append(task_name)
                successful_tools += 1
                
                # Track fallback usage
                if result.get('fallback_used'):
                    processed['fallback_used'].append(task_name)
                
                # Evidence ranking
                processed['evidence_ranking'][task_name] = self._rank_evidence(result, task_name)
            else:
                processed[context_key] = {'error': 'Data outside time synchronization window'}
                logger.warning(f"{task_name} data outside time window")
        
        # Calculate overall tools confidence
        if total_activated_tools > 0:
            processed['tools_confidence'] = successful_tools / total_activated_tools
        else:
            processed['tools_confidence'] = 0.0
        
        # Contradiction detection
        processed['contradictions_detected'] = self._detect_tool_contradictions(processed)
        
        logger.info(f"Results processed: {successful_tools}/{total_activated_tools} tools successful")
        
        return processed
    
    def _is_data_time_synchronized(self, data: Dict[str, Any], current_time: datetime, time_window: timedelta) -> bool:
        """Check if data is within acceptable time window"""
        data_timestamp_str = data.get('timestamp')
        if not data_timestamp_str:
            return True  # Assume current if no timestamp
        
        try:
            data_timestamp = datetime.fromisoformat(data_timestamp_str.replace('Z', '+00:00'))
            time_diff = abs((current_time - data_timestamp).total_seconds())
            return time_diff <= time_window.total_seconds()
        except Exception:
            return True  # Assume valid if parsing fails
    
    def _rank_evidence(self, data: Dict[str, Any], tool_name: str) -> Dict[str, float]:
        """
        INTERNAL SYSTEM: Evidence Ranking
        Rank evidence by timeliness, reliability, signal strength, sentiment, consistency
        """
        ranking = {
            'timeliness': 0.5,
            'reliability': 0.5,
            'signal_strength': 0.5,
            'sentiment_clarity': 0.5,
            'consistency': 0.5,
            'overall_score': 0.5
        }
        
        # Timeliness scoring
        if not data.get('fallback_used'):
            ranking['timeliness'] = 0.9
        else:
            ranking['timeliness'] = 0.3
        
        # Reliability scoring
        if data.get('source', '').endswith('_primary'):
            ranking['reliability'] = 0.9
        elif data.get('fallback_used'):
            ranking['reliability'] = 0.4
        else:
            ranking['reliability'] = 0.7
        
        # Tool-specific signal strength
        if tool_name == 'market_data':
            if data.get('volume', 0) > 1000000:  # High volume
                ranking['signal_strength'] = 0.8
        elif tool_name == 'news':
            if data.get('total_articles', 0) > 5:
                ranking['signal_strength'] = 0.8
        elif tool_name == 'options':
            if data.get('unusual_activity'):
                ranking['signal_strength'] = 0.9
        
        # Sentiment clarity (how clear the signal is)
        sentiment_score = data.get('sentiment_score')
        if sentiment_score is not None:
            # Clear signals are those far from neutral (0.5)
            ranking['sentiment_clarity'] = abs(sentiment_score - 0.5) * 2
        
        # Overall score
        ranking['overall_score'] = sum(ranking.values()) / len([v for k, v in ranking.items() if k != 'overall_score'])
        
        return ranking
    
    def _detect_tool_contradictions(self, processed_data: Dict[str, Any]) -> List[str]:
        """
        INTERNAL SYSTEM: Contradiction Detection
        Detect contradictions between different tool results
        """
        contradictions = []
        
        # Market vs News sentiment contradiction
        market_data = processed_data.get('live_market', {})
        news_data = processed_data.get('live_news', {})
        
        market_change = market_data.get('change_pct', 0)
        news_sentiment = news_data.get('sentiment_score', 0.5)
        
        # Check if price movement contradicts news sentiment
        if market_change > 2.0 and news_sentiment < 0.4:  # Positive move, negative news
            contradictions.append(f"Market up {market_change:.1f}% but news sentiment negative ({news_sentiment:.2f})")
        elif market_change < -2.0 and news_sentiment > 0.6:  # Negative move, positive news  
            contradictions.append(f"Market down {market_change:.1f}% but news sentiment positive ({news_sentiment:.2f})")
        
        # Social vs News sentiment contradiction
        social_data = processed_data.get('live_social', {})
        social_sentiment = social_data.get('sentiment_score', 0.5)
        
        if abs(news_sentiment - social_sentiment) > 0.3:
            contradictions.append(f"News sentiment ({news_sentiment:.2f}) differs from social sentiment ({social_sentiment:.2f})")
        
        # Options vs Market direction contradiction
        options_data = processed_data.get('live_options', {})
        call_put_ratio = options_data.get('call_put_ratio', 1.0)
        
        if market_change > 1.0 and call_put_ratio < 0.5:  # Market up but more puts
            contradictions.append(f"Market rising but heavy put buying (C/P ratio: {call_put_ratio:.2f})")
        elif market_change < -1.0 and call_put_ratio > 2.0:  # Market down but more calls
            contradictions.append(f"Market falling but heavy call buying (C/P ratio: {call_put_ratio:.2f})")
        
        return contradictions
    
    def _create_error_dynamic_context(self, ticker: str, query: str, error_msg: str) -> Dict[str, Any]:
        """Create error response for dynamic context"""
        return {
            'ticker': ticker,
            'query': query,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'tool_activation': {},
            'live_market': {},
            'live_news': {},
            'live_social': {},
            'live_options': {},
            'live_macro': {},
            'tools_confidence': 0.0,
            'tools_executed': [],
            'evidence_ranking': {},
            'contradictions_detected': [],
            'fallback_used': [],
            'error': error_msg
        }
>>>>>>> 47105f3 (Rag_implimentation)
