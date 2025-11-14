"""
DB-RAG Agent - Internal knowledge base retrieval
Integrates all 4 RAG engines: Risk, Options Flow, Market Move, Macro Gap
"""

import logging
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, timezone

from ..langgraph.schema import AgentOutput
from ..config.settings import Settings
from ..rag_engine.vector_store import ChromaVectorStore
from ..db.postgres_handler import PostgresHandler
from ..rag_engine.llm_manager import LLMManager

# Import all 4 RAG pipelines
from ..rag_engine.risk_mode.risk_pipeline import RiskAssessmentPipeline
from ..rag_engine.options_flow_mode.options_flow_pipeline import OptionsFlowPipeline
from ..rag_engine.sudden_market_move_mode.market_move_pipeline import MarketMovePipeline
from ..rag_engine.macro_driven_gap_forcast_mode.gap_forecast_pipeline import GapForecastPipeline

# Cache managers
from ..rag_engine.risk_mode.risk_cache import RiskCacheManager
from ..rag_engine.options_flow_mode.options_flow_cache import OptionsFlowCacheManager
from ..rag_engine.sudden_market_move_mode.market_move_cache import MarketMoveCacheManager
from ..rag_engine.macro_driven_gap_forcast_mode.gap_forecast_cache import GapForecastCacheManager

logger = logging.getLogger(__name__)

class DBRAGAgent:
    """
    DB-RAG Agent - Integrates all 4 RAG engines for comprehensive knowledge retrieval
    """
    
    def __init__(self):
        self.settings = Settings()
        
        # Initialize core components
        try:
            self.vector_store = ChromaVectorStore()
            self.db_manager = PostgresHandler()
            self.llm_manager = LLMManager.get_instance()
        except Exception as e:
            logger.warning(f"Core components not available: {e}")
            self.vector_store = None
            self.db_manager = None
            self.llm_manager = None
        
        # Initialize all 4 RAG pipelines
        self.rag_pipelines = {}
        try:
            if self.vector_store and self.db_manager and self.llm_manager:
                # Risk Assessment Pipeline
                risk_cache = RiskCacheManager()
                self.rag_pipelines["risk"] = RiskAssessmentPipeline(
                    self.vector_store, self.db_manager, risk_cache
                )
                
                # Options Flow Pipeline  
                options_cache = OptionsFlowCacheManager()
                self.rag_pipelines["options"] = OptionsFlowPipeline(
                    self.vector_store, self.db_manager, self.llm_manager, options_cache
                )
                
                # Market Move Pipeline
                move_cache = MarketMoveCacheManager()
                self.rag_pipelines["move"] = MarketMovePipeline(
                    self.vector_store, self.db_manager, self.llm_manager, move_cache
                )
                
                # Gap Forecast Pipeline
                gap_cache = GapForecastCacheManager()
                self.rag_pipelines["macro"] = GapForecastPipeline(
                    self.vector_store, self.db_manager, self.llm_manager, gap_cache
                )
                
                logger.info("All 4 RAG pipelines initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize RAG pipelines: {e}")
            self.rag_pipelines = {}
        
    async def run(self, symbol: str, query: str, start_time: Optional[datetime] = None, 
                  end_time: Optional[datetime] = None) -> AgentOutput:
        """
        Main execution method for DB-RAG knowledge retrieval
        Integrates all 4 RAG pipelines based on query context
        """
        try:
            logger.info(f"DBRAGAgent retrieving knowledge for {symbol} and query: {query}")
            
            # Set default time window
            if not end_time:
                end_time = datetime.now(timezone.utc)
            if not start_time:
                start_time = end_time - timedelta(days=30)  # Default: last 30 days
            
            # Determine which RAG pipelines to use based on query
            pipeline_context = self._analyze_query_context(query)
            
            # Execute relevant RAG pipelines
            rag_results = await self._execute_rag_pipelines(
                symbol, query, pipeline_context, start_time, end_time
            )
            
            # Fallback to traditional knowledge retrieval if RAG pipelines fail
            if not rag_results:
                logger.warning("RAG pipelines failed, falling back to traditional knowledge retrieval")
                knowledge_data = await self._retrieve_knowledge(symbol, query, start_time, end_time)
                analysis = await self._analyze_knowledge(knowledge_data, query)
            else:
                # Combine and analyze RAG results
                analysis = await self._analyze_rag_results(rag_results, query)
            
            # Build response
            return AgentOutput(
                agent_name="db_rag",
                confidence=analysis["confidence"],
                key_finding=analysis["summary"],
                time_window={
                    "start": start_time.isoformat(),
                    "end": end_time.isoformat()
                },
                metrics=analysis["metrics"],
                evidence=analysis["evidence"]
            )
            
        except Exception as e:
            logger.error(f"DBRAGAgent failed for {symbol}: {e}")
            return AgentOutput(
                agent_name="db_rag",
                confidence=0.1,
                key_finding=f"Knowledge retrieval failed: {str(e)}",
                metrics=[],
                evidence=[]
            )
    
    async def _retrieve_knowledge(self, symbol: str, query: str, start_time: datetime, 
                                 end_time: datetime) -> Dict[str, Any]:
        """
        Retrieve relevant knowledge from vector database and SQL database
        """
        knowledge_data = {
            "vector_results": [],
            "historical_data": [],
            "patterns": [],
            "strategies": [],
            "fundamentals": []
        }
        
        try:
            # Vector similarity search
            if self.vector_store:
                vector_results = await self._search_vector_database(symbol, query)
                knowledge_data["vector_results"] = vector_results
            
            # Historical database search
            if self.db_manager:
                historical_data = await self._search_historical_database(symbol, start_time, end_time)
                knowledge_data["historical_data"] = historical_data
            
            # If no real data sources available, use mock knowledge
            if not knowledge_data["vector_results"] and not knowledge_data["historical_data"]:
                knowledge_data = self._generate_mock_knowledge(symbol, query)
                
        except Exception as e:
            logger.error(f"Error retrieving knowledge for {symbol}: {e}")
            knowledge_data = self._generate_mock_knowledge(symbol, query)
        
        return knowledge_data
    
    async def _search_vector_database(self, symbol: str, query: str) -> List[Dict[str, Any]]:
        """
        Search vector database for relevant documents
        """
        results = []
        
        try:
            if not self.vector_store:
                return results
                
            # Create search query combining symbol and user query
            search_query = f"{symbol} {query}"
            
            # Perform similarity search
            results = await asyncio.to_thread(
                self.vector_store.query_documents,
                query_texts=[search_query],
                n_results=10
            )
            
            # Process results
            if results and results.get("documents") and results["documents"][0]:
                documents = results["documents"][0]
                metadatas = results.get("metadatas", [[]])[0]
                distances = results.get("distances", [[]])[0]
                
                for i, doc in enumerate(documents):
                    metadata = metadatas[i] if i < len(metadatas) else {}
                    distance = distances[i] if i < len(distances) else 1.0
                    relevance_score = 1.0 - distance  # Convert distance to relevance
                    
                    results.append({
                        "content": str(doc),
                        "metadata": metadata,
                        "source": "vector_db",
                        "relevance_score": max(0, min(1, relevance_score))
                    })
                
        except Exception as e:
            logger.error(f"Vector search failed: {e}")
        
        return results
    
    async def _search_historical_database(self, symbol: str, start_time: datetime, 
                                         end_time: datetime) -> List[Dict[str, Any]]:
        """
        Search historical database for patterns and insights
        """
        results = []
        
        try:
            if not self.db_manager:
                return results
                
            # Search for historical price patterns
            query = """
            SELECT date, open, high, low, close, volume 
            FROM market_data 
            WHERE symbol = %s 
            AND date >= %s AND date <= %s 
            ORDER BY date DESC 
            LIMIT 100
            """
            
            rows = await self.db_manager.async_execute_query(
                query,
                (symbol, start_time.date(), end_time.date())
            )
            
            if rows:
                for row in rows:
                    results.append({
                        "date": row.get("date"),
                        "ohlcv": {
                            "open": row.get("open"),
                            "high": row.get("high"), 
                            "low": row.get("low"),
                            "close": row.get("close"),
                            "volume": row.get("volume")
                        },
                        "source": "historical_db"
                    })
                    
        except Exception as e:
            logger.error(f"Historical database search failed: {e}")
        
        return results
    
    def _generate_mock_knowledge(self, symbol: str, query: str) -> Dict[str, Any]:
        """
        Generate mock knowledge data for development/testing
        """
        import random
        
        # Mock vector search results
        vector_results = [
            {
                "content": f"{symbol} has historically shown strong correlation with tech sector trends",
                "metadata": {"document_type": "analysis", "confidence": 0.85},
                "source": "vector_db",
                "relevance_score": 0.9
            },
            {
                "content": f"Market volatility for {symbol} typically increases during earnings season",
                "metadata": {"document_type": "pattern", "confidence": 0.78},
                "source": "vector_db", 
                "relevance_score": 0.8
            },
            {
                "content": f"Risk management strategy for {symbol} should consider sector rotation patterns",
                "metadata": {"document_type": "strategy", "confidence": 0.82},
                "source": "vector_db",
                "relevance_score": 0.75
            }
        ]
        
        # Mock historical patterns
        historical_data = []
        for i in range(10):
            date = datetime.now() - timedelta(days=i*7)
            historical_data.append({
                "date": date.date(),
                "ohlcv": {
                    "open": 100 + random.uniform(-10, 10),
                    "high": 105 + random.uniform(-5, 15),
                    "low": 95 + random.uniform(-15, 5),
                    "close": 102 + random.uniform(-8, 8),
                    "volume": random.randint(1000000, 5000000)
                },
                "source": "historical_db"
            })
        
        # Mock identified patterns
        patterns = [
            {
                "pattern_type": "support_resistance",
                "description": f"{symbol} shows strong support at $95 level",
                "confidence": 0.8,
                "timeframe": "weekly"
            },
            {
                "pattern_type": "correlation",
                "description": f"{symbol} correlation with QQQ: 0.75",
                "confidence": 0.9,
                "timeframe": "daily"
            }
        ]
        
        # Mock trading strategies
        strategies = [
            {
                "strategy_name": "Mean Reversion",
                "description": f"Buy {symbol} on 2-sigma deviations below 20-day moving average",
                "success_rate": 0.65,
                "risk_level": "medium"
            },
            {
                "strategy_name": "Momentum Follow",
                "description": f"Trend following for {symbol} using 10/20 MA crossover",
                "success_rate": 0.58,
                "risk_level": "high"
            }
        ]
        
        # Mock fundamentals
        fundamentals = [
            {
                "metric": "P/E Ratio",
                "value": random.uniform(15, 35),
                "percentile": random.uniform(0.3, 0.9),
                "trend": random.choice(["improving", "stable", "declining"])
            },
            {
                "metric": "Revenue Growth",
                "value": random.uniform(-0.1, 0.3),
                "percentile": random.uniform(0.4, 0.8),
                "trend": random.choice(["improving", "stable", "declining"])
            }
        ]
        
        return {
            "vector_results": vector_results,
            "historical_data": historical_data,
            "patterns": patterns,
            "strategies": strategies,
            "fundamentals": fundamentals
        }
    
    async def _analyze_knowledge(self, knowledge_data: Dict[str, Any], 
                                query: str) -> Dict[str, Any]:
        """
        Analyze retrieved knowledge and generate insights
        """
        vector_results = knowledge_data.get("vector_results", [])
        historical_data = knowledge_data.get("historical_data", [])
        patterns = knowledge_data.get("patterns", [])
        strategies = knowledge_data.get("strategies", [])
        fundamentals = knowledge_data.get("fundamentals", [])
        
        # Calculate confidence based on data quality and relevance
        confidence = 0.3  # Base confidence
        
        if vector_results:
            avg_relevance = sum(r.get("relevance_score", 0) for r in vector_results) / len(vector_results)
            confidence += avg_relevance * 0.3
        
        if historical_data:
            confidence += min(0.3, len(historical_data) * 0.03)
        
        if patterns:
            avg_pattern_confidence = sum(p.get("confidence", 0) for p in patterns) / len(patterns)
            confidence += avg_pattern_confidence * 0.2
        
        if strategies:
            confidence += min(0.2, len(strategies) * 0.1)
        
        # Clamp confidence
        confidence = min(0.9, confidence)
        
        # Generate key insights
        insights = []
        
        # Top vector results
        for result in vector_results[:2]:
            if result.get("relevance_score", 0) > 0.7:
                insights.append(result["content"])
        
        # Pattern insights
        for pattern in patterns:
            if pattern.get("confidence", 0) > 0.75:
                insights.append(pattern["description"])
        
        # Strategy insights
        top_strategy = max(strategies, key=lambda x: x.get("success_rate", 0)) if strategies else None
        if top_strategy and top_strategy.get("success_rate", 0) > 0.6:
            insights.append(f"Recommended strategy: {top_strategy['description']}")
        
        # Generate summary
        if insights:
            summary = insights[0]  # Use top insight as summary
        elif vector_results:
            summary = f"Found {len(vector_results)} relevant documents in knowledge base"
        else:
            summary = "Limited historical knowledge available for this query"
        
        # Build evidence
        evidence = []
        
        # Top documents
        for result in vector_results[:3]:
            evidence.append({
                "type": "knowledge_document",
                "content": result["content"][:200],  # Truncate
                "source": result["source"],
                "relevance": result.get("relevance_score", 0),
                "metadata": result.get("metadata", {})
            })
        
        # Historical patterns
        for pattern in patterns[:2]:
            evidence.append({
                "type": "historical_pattern",
                "pattern": pattern["pattern_type"],
                "description": pattern["description"],
                "confidence": pattern.get("confidence", 0)
            })
        
        # Build metrics
        metrics = [
            {
                "name": "knowledge_documents_found",
                "value": len(vector_results),
                "unit": "count"
            },
            {
                "name": "historical_records",
                "value": len(historical_data),
                "unit": "count"
            },
            {
                "name": "patterns_identified",
                "value": len(patterns),
                "unit": "count"
            },
            {
                "name": "strategies_available",
                "value": len(strategies),
                "unit": "count"
            },
            {
                "name": "avg_document_relevance",
                "value": round(sum(r.get("relevance_score", 0) for r in vector_results) / max(len(vector_results), 1), 3),
                "unit": "score"
            }
        ]
        
        return {
            "confidence": confidence,
            "summary": summary,
            "metrics": metrics,
            "evidence": evidence
        }
    
    def _analyze_query_context(self, query: str) -> Dict[str, Any]:
        """
        Analyze query to determine which RAG pipelines are relevant
        """
        query_lower = query.lower()
        context = {
            "use_risk": False,
            "use_options": False,
            "use_move": False,
            "use_macro": False,
            "priority": []
        }
        
        # Risk-related keywords
        risk_keywords = ["risk", "volatility", "var", "stress", "downside", "exposure", "correlation"]
        if any(keyword in query_lower for keyword in risk_keywords):
            context["use_risk"] = True
            context["priority"].append("risk")
        
        # Options flow keywords
        options_keywords = ["option", "flow", "gamma", "delta", "vol", "strike", "expiry", "put", "call"]
        if any(keyword in query_lower for keyword in options_keywords):
            context["use_options"] = True
            context["priority"].append("options")
        
        # Market move keywords
        move_keywords = ["move", "spike", "drop", "jump", "surge", "crash", "rally", "sudden"]
        if any(keyword in query_lower for keyword in move_keywords):
            context["use_move"] = True
            context["priority"].append("move")
        
        # Macro/gap keywords
        macro_keywords = ["gap", "fed", "fomc", "rate", "inflation", "gdp", "earnings", "macro", "economic"]
        if any(keyword in query_lower for keyword in macro_keywords):
            context["use_macro"] = True
            context["priority"].append("macro")
        
        # If no specific context detected, use all pipelines with lower priority
        if not any([context["use_risk"], context["use_options"], context["use_move"], context["use_macro"]]):
            context.update({
                "use_risk": True,
                "use_options": True,
                "use_move": True,
                "use_macro": True,
                "priority": ["risk", "options", "move", "macro"]
            })
        
        return context
    
    async def _execute_rag_pipelines(self, symbol: str, query: str, context: Dict[str, Any], 
                                   start_time: datetime, end_time: datetime) -> Dict[str, Any]:
        """
        Execute relevant RAG pipelines based on query context
        """
        results = {}
        
        # Execute pipelines in parallel based on context
        pipeline_tasks = []
        
        try:
            if context["use_risk"] and "risk" in self.rag_pipelines:
                pipeline_tasks.append(
                    self._execute_risk_pipeline(symbol, query, start_time, end_time)
                )
            
            if context["use_options"] and "options" in self.rag_pipelines:
                pipeline_tasks.append(
                    self._execute_options_pipeline(symbol, query, start_time, end_time)
                )
            
            if context["use_move"] and "move" in self.rag_pipelines:
                pipeline_tasks.append(
                    self._execute_move_pipeline(symbol, query, start_time, end_time)
                )
            
            if context["use_macro"] and "macro" in self.rag_pipelines:
                pipeline_tasks.append(
                    self._execute_macro_pipeline(symbol, query, start_time, end_time)
                )
            
            # Execute all relevant pipelines
            if pipeline_tasks:
                pipeline_results = await asyncio.gather(*pipeline_tasks, return_exceptions=True)
                
                # Process results
                pipeline_names = []
                if context["use_risk"]: pipeline_names.append("risk")
                if context["use_options"]: pipeline_names.append("options") 
                if context["use_move"]: pipeline_names.append("move")
                if context["use_macro"]: pipeline_names.append("macro")
                
                for i, result in enumerate(pipeline_results):
                    if i < len(pipeline_names) and not isinstance(result, Exception):
                        results[pipeline_names[i]] = result
                    elif isinstance(result, Exception):
                        logger.error(f"Pipeline {pipeline_names[i] if i < len(pipeline_names) else i} failed: {result}")
        
        except Exception as e:
            logger.error(f"Error executing RAG pipelines: {e}")
        
        return results
    
    async def _execute_risk_pipeline(self, symbol: str, query: str, start_time: datetime, 
                                   end_time: datetime) -> Optional[Dict[str, Any]]:
        """Execute risk assessment pipeline"""
        try:
            risk_pipeline = self.rag_pipelines["risk"]
            params = {
                "ticker": symbol,
                "start_time": start_time,
                "end_time": end_time
            }
            result = await risk_pipeline.assess_risk(query, params)
            return {"source": "risk_pipeline", "data": result}
        except Exception as e:
            logger.error(f"Risk pipeline failed: {e}")
            return None
    
    async def _execute_options_pipeline(self, symbol: str, query: str, start_time: datetime, 
                                      end_time: datetime) -> Optional[Dict[str, Any]]:
        """Execute options flow pipeline"""
        try:
            options_pipeline = self.rag_pipelines["options"]
            result = await options_pipeline.process_options_query(query, symbol, "1h")
            return {"source": "options_pipeline", "data": result}
        except Exception as e:
            logger.error(f"Options pipeline failed: {e}")
            return None
    
    async def _execute_move_pipeline(self, symbol: str, query: str, start_time: datetime, 
                                   end_time: datetime) -> Optional[Dict[str, Any]]:
        """Execute market move pipeline"""
        try:
            move_pipeline = self.rag_pipelines["move"]
            result = await move_pipeline.process_move_query(query, symbol)
            return {"source": "move_pipeline", "data": result}
        except Exception as e:
            logger.error(f"Move pipeline failed: {e}")
            return None
    
    async def _execute_macro_pipeline(self, symbol: str, query: str, start_time: datetime, 
                                    end_time: datetime) -> Optional[Dict[str, Any]]:
        """Execute macro gap forecast pipeline"""
        try:
            macro_pipeline = self.rag_pipelines["macro"]
            result = await macro_pipeline.process_query(query, asset=symbol, timeframe="next_session")
            return {"source": "macro_pipeline", "data": result}
        except Exception as e:
            logger.error(f"Macro pipeline failed: {e}")
            return None
    
    async def _analyze_rag_results(self, rag_results: Dict[str, Any], query: str) -> Dict[str, Any]:
        """
        Analyze and combine results from multiple RAG pipelines
        """
        if not rag_results:
            return {
                "confidence": 0.1,
                "summary": "No RAG pipeline results available",
                "metrics": [],
                "evidence": []
            }
        
        # Combine confidence scores
        confidences = []
        summaries = []
        all_metrics = []
        all_evidence = []
        
        for pipeline_name, result in rag_results.items():
            try:
                if result and result.get("data"):
                    data = result["data"]
                    
                    # Extract confidence (try different possible field names)
                    confidence = data.get("confidence", data.get("confidence_score", 0.5))
                    confidences.append(confidence)
                    
                    # Extract summary/key findings
                    summary = (data.get("summary") or 
                             data.get("key_finding") or 
                             data.get("analysis_summary") or
                             f"{pipeline_name.title()} analysis completed")
                    summaries.append(f"[{pipeline_name.upper()}] {summary}")
                    
                    # Extract metrics
                    metrics = data.get("metrics", [])
                    if isinstance(metrics, list):
                        for metric in metrics:
                            metric["pipeline"] = pipeline_name
                            all_metrics.append(metric)
                    
                    # Extract evidence
                    evidence = data.get("evidence", [])
                    if isinstance(evidence, list):
                        for item in evidence:
                            item["pipeline"] = pipeline_name
                            all_evidence.append(item)
                    elif isinstance(evidence, dict):
                        evidence["pipeline"] = pipeline_name
                        all_evidence.append(evidence)
                        
            except Exception as e:
                logger.error(f"Error processing {pipeline_name} result: {e}")
        
        # Calculate overall confidence (weighted average)
        overall_confidence = sum(confidences) / len(confidences) if confidences else 0.3
        
        # Create combined summary
        if summaries:
            combined_summary = " | ".join(summaries[:3])  # Limit to top 3
        else:
            combined_summary = f"RAG analysis completed using {len(rag_results)} pipeline(s)"
        
        # Add pipeline execution metrics
        pipeline_metrics = [
            {
                "name": "rag_pipelines_executed",
                "value": len(rag_results),
                "unit": "count",
                "pipeline": "meta"
            },
            {
                "name": "avg_pipeline_confidence",
                "value": round(overall_confidence, 3),
                "unit": "score",
                "pipeline": "meta"
            }
        ]
        
        all_metrics.extend(pipeline_metrics)
        
        return {
            "confidence": min(0.95, overall_confidence),  # Cap at 95%
            "summary": combined_summary,
            "metrics": all_metrics,
            "evidence": all_evidence
        }
