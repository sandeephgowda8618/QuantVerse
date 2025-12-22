# QuantVerse uRISK: Institutional Financial Intelligence via RAG & Multi-Agent Orchestration

## Introduction & Purpose
QuantVerse uRISK delivers advanced institutional financial intelligence by combining internal data pipelines with modern language models. Its core is a Retrieval-Augmented Generation (RAG) system that integrates a PostgreSQL database and a ChromaDB vector store to ground LLM outputs in verified evidence. This approach produces auditable, evidence-backed insights across specialized financial modules, significantly reducing hallucination risks. The platform targets use cases like real-time risk monitoring, options-flow interpretation, market-move explanation, and macro-gap forecasting, delivering both JSON-formatted machine-readable outputs and human-readable analyses for traders and quant teams.

---

## System Architecture

![uRISK End-to-End Architecture & Agent Pipeline](docs/image/uRISK_End-to-End_Architecture_&_Agent_Pipeline.png)

- **User Interfaces:** Terminal CLI (web dashboard removed in CLI-only version)
- **LangGraph Orchestrator:** Supervisor → Fusion → Narrative (Llama 3.1)
- **Real-Time Agents:** 7 parallel agents returning strict AgentOutput JSON
- **Data & Tools:** Postgres, Chroma, internal tools, external APIs

The architecture is a chain: PostgreSQL → ChromaDB (Vector Store) → RAG Engine → LLM, ensuring that LLM-generated insights are fully auditable and grounded in data.

---

## Multi-Agent Orchestration with LangGraph

![LangGraph Agent Architecture](docs/image/langgraph_architecture.png)

- **User Query:** Initial request or interaction from the user
- **uRISKOrchestrator:** Manages and directs the overall workflow
- **SupervisorNode:** Oversees and controls operational tasks
- **Agent Layer → Fusion:** Combines data from multiple agent layers

LangGraph orchestrates the multi-agent workflow. A SupervisorNode parses the user query and fans out tasks to specialist agent nodes (Market, News, Social, Options, Macro, Risk, DB-RAG). After all agents finish, a FusionNode combines their JSON outputs, and a NarrativeNode (using Llama 3.1) converts the fused result into a coherent natural-language explanation.

---

## Database Schema & Data Flow

![uRISK Database Schema Overview](docs/image/database_schema.png)

- **Core Tables (Postgres):** assets, market_prices, news_headlines, news_sentiment, regulatory_events, anomalies, price_gaps
- **Vector Store (ChromaDB):** Stores text chunks tagged by ticker and risk type, each with a 768-d embedding

Each database table is linked to one or more agents, supporting real-time reasoning and rich internal knowledge for the RAG pipeline.

---

## DB-RAG Agent: Curated Knowledge Base Retrieval

![DB-RAG Agent Pipeline](docs/image/db_rag_agent.png)

- **User Query Context → Embedding Model → Vector Retrieval (ChromaDB) & PostgreSQL Tables → Evidence Ranking → DB-RAG Agent → AgentOutput JSON**

The DB-RAG Agent provides deep, contextual financial knowledge, leveraging a hybrid retrieval system for accuracy and relevance.

---

## System Validation & Metrics

![System Validation & Metrics](docs/image/system_validation.png)

- **Real-Time Agent Execution:** All agents respond with structured AgentOutput JSON
- **LangGraph Orchestration Success:** Supervisor → Agents → Fusion → Narrative works end-to-end
- **CLI + Session Memory Working:** Query history, session_id, and timestamps logged correctly
- **Fusion Attribution Integrity:** Each response produces attribution across Market/News/Social/etc.
- **Confidence Scoring Stable (~0.85):** Consistent model reasoning quality
- **Error Handling Captured in Logs:** Full context for all errors

---

## Core Financial Intelligence Modules
- **Core Risk Module:** Proactive risk monitoring and anomaly detection
- **Options Flow Interpreter:** Institutional options market activity analysis
- **Move Explainer:** Diagnoses sudden market moves
- **Macro Gap Forecaster:** Predicts overnight opening gaps based on macroeconomic events

Each agent operates on specific data inputs and emits a structured JSON output, supporting transparency and traceability.

---

## How to Set Up and Run (CLI-Only)

1. **Clone and Install**
   ```bash
   git clone <your-repo-url>
   cd QuantVerse/urisk
   pip install -r requirements.txt
   ```
2. **Configure Environment**
   - Copy `.env.example` to `.env` and fill in your API keys and database credentials.
   - Make sure your PostgreSQL and ChromaDB are running and accessible.
3. **Initialize Database (if needed)**
   ```bash
   createdb quantverse
   psql -d quantverse -f backend/db/migrations/001_init.sql
   psql -d quantverse -f backend/db/seed/seed_assets.sql
   ```
4. **Run the CLI**
   ```bash
   python main.py
   ```
   - The CLI will launch in your terminal. Type `help` for available commands.
   - All agent and LLM workflows are available via the CLI.

---

## Notes
- **No web server or REST API is included in this version.**
- All FastAPI, uvicorn, and web UI code has been removed for security and simplicity.
- If you need to restore API/web functionality, see previous commits or the `docs/` folder.

---

## Project Status
- **This CLI-only version is fully functional and ready for production or research use.**
- All agent, LLM, and data workflows are accessible from the terminal.

---

For more details, see the `docs/` folder.