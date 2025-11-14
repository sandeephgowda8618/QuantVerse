# LangGraph Multi-Agent System

QuantVerse uRISK uses a multi-agent architecture, where each agent is an AI module specialized for a type of financial intelligence. The LangGraph orchestrator coordinates these agents to answer complex queries.

---

## What is an Agent?
- An agent is a Python class that implements a standardized `run()` method.
- Each agent fetches, analyzes, and summarizes a specific kind of data (market, news, social, etc.).
- All agents inherit from a common interface for consistency.

---

## Main Agents
| Agent Name   | Purpose                                 | Example Output                        |
|--------------|-----------------------------------------|---------------------------------------|
| Market       | Real-time prices, volume, indicators    | "NVDA up 2% on high volume"           |
| News         | News headlines, sentiment analysis      | "Positive news: new product launch"   |
| Social       | Reddit/Twitter sentiment                | "Reddit sentiment: bullish"           |
| Options      | Options flow, unusual activity          | "Spike in call volume for TSLA"       |
| Macro        | Economic events, FOMC, CPI, etc.        | "FOMC dovish, likely gap up"          |
| Risk         | Multi-layered risk scoring              | "Risk score: 0.72 (medium)"           |
| DB-RAG       | Historical patterns, knowledge base     | "Similar event: 2020 crash"           |

---

## Orchestration Flow
1. **Supervisor Node** parses the user query.
2. **Dispatches tasks** to relevant agents in parallel.
3. **Fusion Node** combines agent outputs into a unified result.
4. **Narrative Node** (LLM) generates a natural-language explanation.

---

## For Students
- See `backend/agents/` for agent code.
- See `backend/langgraph/supervisor.py` and `orchestrator.py` for orchestration logic.
- You can add your own agent by following the interface and registering it in the factory.
