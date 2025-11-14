# QuantVerse uRISK: Institutional Financial Intelligence via RAG & Multi-Agent Orchestration

---

## Introduction & Purpose

QuantVerse uRISK is designed to deliver advanced institutional financial intelligence by combining internal data pipelines with modern language models. Its core is a Retrieval-Augmented Generation (RAG) system that integrates a PostgreSQL database and a ChromaDB vector store (≈301K records, 188K text chunks) to ground LLM outputs in verified evidence. This approach produces auditable, evidence-backed insights across four specialized financial modules, significantly reducing hallucination risks. The platform targets use cases like real-time risk monitoring, options-flow interpretation, market-move explanation, and macro-gap forecasting, delivering both JSON-formatted machine-readable outputs and human-readable analyses for traders and quant teams.

---

## System Architecture

![uRISK End-to-End Architecture & Agent Pipeline](docs/image/uRISK_End-to-End_Architecture__.png)

At its core, uRISK uses a multi-stage data architecture that ties together traditional and vector databases. All market and news data are stored in PostgreSQL tables (e.g. `assets`, `market_prices`, `news_headlines`, `news_sentiment`, `regulatory_events`, `anomalies`, `price_gaps`). A separate ChromaDB vector store holds semantically indexed text chunks (with 768-d embeddings) extracted from these tables for fast retrieval. These schemas power the multi-agent system: for example, `market_prices` feed the Market, Risk, and Macro agents, `news_headlines` and `news_sentiment` feed the News agent, and so on. Data flows from the database into the RAG pipeline and vector store, ensuring that each agent and the RAG engine have rich internal knowledge to draw on. The overall architecture is a chain:

```
PostgreSQL → ChromaDB (Vector Store) → RAG Engine → LLM
```

which ensures that LLM-generated insights are fully auditable, significantly reducing the risk of hallucinations. Key schema definitions (listed below) and their agent linkages illustrate the structured data foundation:

### Core Tables (Postgres):
- `assets` (ticker, name, exchange, sector, country)
- `market_prices` (timestamped OHLCV data)
- `news_headlines` (+sentiment) (ticker, headline text, source, timestamp, sentiment score)
- `regulatory_events` (e.g. SEC filings, title/body)
- `anomalies` (detected in market data)
- `price_gaps` (overnight gap %, direction)

### Vector Store (ChromaDB):
- Stores text chunks (`text_chunk`) tagged by ticker and risk type, each with a 768-d embedding. This enables semantic retrieval by the DB-RAG agent.

Each database table is linked to one or more agents (e.g. `market_prices` → Market, Risk, Macro agents; `news_headlines`→News agent; `anomalies`→Risk agent). This multi-source design supports real-time reasoning: internal tools feed Postgres/Chroma, while planned APIs will bring live external data (see below).

---

## 3-Stage RAG Pipeline

The uRISK backend is organized into a three-stage RAG pipeline.

### Stage 1 – Core RAG Orchestration
This fully-operational stage provides foundational RAG orchestration across all modules. It retrieves contextually relevant evidence from the PostgreSQL tables and ChromaDB vector store, assembling a structured context (textual evidence + metadata) to pass to the LLM. By grounding queries in internal data, Stage 1 ensures auditable, evidence-backed LLM responses.

### Stage 2 – Dynamic Tools Layer
Currently under development, Stage 2 is designed to pull real-time external signals (live market quotes, breaking news, social media sentiment, options data, etc.) via dedicated APIs. Integrating these feeds will enrich the analytical context, enhancing timeliness and relevance. The architecture is built for low latency, allowing modular addition of new data sources without disrupting core workflows.

### Stage 3 – Fusion Engine
Once all agent-specific analyses complete, Stage 3 orchestrates merging diverse data streams. The Fusion Engine aggregates and resolves potentially overlapping or conflicting signals: it combines the database-derived evidence with any dynamic data and LLM syntheses, computes attribution weights, and formulates a consolidated, UI-ready payload. This final stage handles attribution and prepares UI-ready payloads, ensuring comprehensive and actionable insights with high confidence. Across the pipeline, a low-latency router moves the request:

```
Router → Stage1 (Core RAG) → Stage2 (Tools) → Stage3 (Fusion) → Final Response
```

---

## LangGraph-Orchestrated Multi-Agent System

![LangGraph Agent Architecture](docs/image/langgraph_architecture.png)

LangGraph orchestrates the multi-agent workflow. A SupervisorNode parses the user query (symbols, time window, intent) and fans out tasks to specialist agent nodes (Market, News, Social, Options, Macro, Risk, DB-RAG). After all agents finish, a FusionNode combines their JSON outputs, and a NarrativeNode (using Llama 3.1) converts the fused result into a coherent natural-language explanation.

The uRISK agents are managed by a LangGraph state graph, which formalizes the flow. The SupervisorNode is the system’s “brain”: it normalizes the query (extracting ticker symbols, timeframes, and intent), determines which agents to launch, and initializes the OrchestratorState structure. For example, a CLI query like:

```json
{"query": "Explain NVDA drop today", "ticker": "NVDA", "start_ts": "2025-11-14T10:00:00Z", "end_ts": "2025-11-14T10:15:00Z", "mode": "auto"}
```

gets converted into an internal state with fields like `query_text`, `symbol`, `time window`, plus empty lists for `modules_used` and `agent_outputs`.

Each AgentNode (MarketNode, NewsNode, etc.) is a separate LangGraph node. In parallel, they fetch and process data, running their specialized logic, then append a structured JSON AgentOutput to `state.agent_outputs`. All agent outputs follow a unified schema (see sidebar). This parallel “fan-out” is handled automatically by LangGraph, which executes all relevant agents simultaneously for efficiency.

Once all agents complete, the FusionNode is triggered. It merges overlapping insights, assigns provenance weights (based on each agent’s confidence and evidence support), and detects any contradictions among agents. The result is a consolidated FusionOutput JSON that lists each contributing agent, their confidence scores, and a “root cause summary” of key findings. For example:

```json
{
  "agents": [
    {"agent_name": "market", "confidence": 0.87, "key_finding": "..."},
    {"agent_name": "news",   "confidence": 0.91, "key_finding": "..."}
  ],
  "attribution": {"market": 0.50, "news": 0.30, "social": 0.15, "macro": 0.05},
  "overall_confidence": 0.84,
  "root_cause_summary": "Regulatory headlines + liquidity vacuum."
}
```

Finally, a NarrativeNode (LLM) takes this structured fusion result and generates a human-readable explanation (often bullet-pointed), embedding the key findings with their evidence and confidence. For example, it might produce a short report like:

> "A significant sell-off was driven by negative regulatory news and a sudden liquidity drop (confidence 84%), with corroborating headlines and orderbook data."

The orchestration is fully modular – new agents or data sources can be added by inserting nodes into the LangGraph without changing the overall flow.

---

## Core Financial Intelligence Modules

![uRISK Database Schema Overview](docs/image/database_schema.png)

uRISK comprises four specialized RAG-enabled modules, each addressing a key financial analytics need:

### Core Risk Module
A hub for proactive risk monitoring and anomaly detection. It continuously analyzes market data, news sentiment, and options anomalies to identify unusual patterns. Key features include multi-layered risk scoring (liquidity, regulatory, counterparty, etc.) and integration of qualitative (news) and quantitative (price, options) signals. It exposes FastAPI endpoints (e.g. `POST /risk-assessment`, `GET /risk-status`, `/health`) for on-demand risk evaluation. Inputs come from internal feeds: anomalies, market_prices, and news_sentiment tables feed the assessments. The module outputs real-time JSON summaries (with radar-chart metrics for each risk type) and tracks system KPIs such as average confidence of results, number of evidence chunks used, and sub-2-second response targets. For example, during execution it might report:

> "Elevated liquidity + regulatory risk during selloff" (confidence 0.80) with associated numeric risk scores.

### Options Flow Interpreter
Parses institutional options market activity to reveal directional pressures. It “demystifies complex options data” by converting raw transactions into concise insights. It detects large block trades, extreme implied volatility moves, put-call imbalances, etc., that signal institutional positioning. Its output includes a human-readable “insight” string, a list of “reasons” (justifying that insight), a confidence score, and evidence snippets (e.g. trade tickets). For instance:

```json
{
  "insight": "Significant bullish sentiment observed in AAPL options.",
  "reasons": "Large call sweep at 180 strike + 15% IV jump",
  "confidence": 0.85,
  "evidence": [
    "AAPL 2023-11-17 C180 @ 1.50 (Block Trade)",
    "AAPL IV +15% on 2023-10-26"
  ]
}
```

This module’s back-end uses a four-stage pipeline: querying raw option chains, retrieving relevant historical patterns from the vector store, running LLM interpretation, and formatting the output. It runs under `POST /member1/options-flow` with strict validation; outputs are non-advisory, focusing on interpretation with confidence calibration and evidence tagging for transparency.

### Move Explainer
Diagnoses sudden market moves by identifying root causes. Given a ticker and timestamp of a significant price jump/drop (>≈2%), it automatically gathers context and generates a ranked explanation. For example, input “TSLA @ 2025-11-14 09:30” would trigger analysis of a ±30-min window around that time. It outputs a short summary of the move, a ranking of likely causes, and timestamped evidence. Use cases include incident response, trade post-mortems, and compliance logs. Under the hood, it runs a parallelized pipeline: (1) defines an analysis window around the event, (2) simultaneously collects price series, sentiment, and outage reports, (3) retrieves relevant historical evidence from ChromaDB, and (4) invokes an LLM to generate an explanation in a structured “movement_explanation” format. For example:

> “BTC dropped 4.8% after a major exchange outage was reported, causing a sudden sell-off.”

Helper endpoints can even detect significant moves and suggest analysis timestamps. This design supports both crypto and equities by providing timely, evidence-based explanations of abrupt shifts.

### Macro Gap Forecaster
Predicts overnight opening gaps based on macroeconomic events. It uses key economic announcements (FOMC decisions, inflation data, central bank policies, etc.) to forecast the probability, direction, and size of the next-day market gap. The model integrates historical patterns: e.g. computing “gap_up_prob” or “avg_gap_size” from past similar events. For instance, it may report a 73% probability of a gap-up (+1.2%) if the Fed hikes rates. It provides a dedicated endpoint (`POST /member3/macro-gap`) for forecasts and helper APIs to fetch event history. By combining macro news sentiment, current futures data (pre-market), and past event analogs, it outputs confidence-scored gap predictions. (The figure above illustrates how announcements like FOMC or RBI moves, along with futures and sentiment, feed into the forecast engine.) This module’s output includes the forecast probability and factors (e.g. “Fed Decisions 73% chance +1.2% gap”) for UI display.

---

## Agent Responsibilities and Outputs

Each of the seven real-time agents operates on specific data inputs and emits a structured JSON output (following the Unified AgentOutput schema). Below are their roles, inputs/outputs, and example JSON excerpts:

### MarketDataAgent
**Purpose:** Analyzes intraday price action for liquidity events and momentum signals. It fetches real-time candles and quotes from providers (Primary: Polygon; fallbacks: Alpaca, Tiingo, TwelveData) as well as historical price data from `market_prices`. It computes quantitative features (VWAP deviation, volume spikes, orderbook imbalance, put/call skew, short-interval returns/volatility) and identifies anomalies (e.g. liquidity vacuum).
**Output:** Returns a JSON with metrics and a concise finding. Example (15-min window):

```json
{
  "agent_name": "market",
  "confidence": 0.92,
  "time_window": {"start": "2025-11-14T10:00:00Z", "end": "2025-11-14T10:15:00Z"},
  "key_finding": "Sharp liquidity vacuum triggered a 3.2% drop.",
  "metrics": [
    {"name": "price_series", "type": "timeseries", "points": [/* candle O/H/L/C/V */]},
    {"name": "vwap_deviation", "value": -1.7},
    {"name": "volume_spike_factor", "value": 3.8},
    {"name": "orderbook_imbalance", "value": -0.74}
  ],
  "evidence": []
}
```

Integration: Ingests data from the Postgres `market_prices` table and real-time APIs. It supplies structured, chart-ready metrics to the fusion layer.

### NewsAgent
**Purpose:** Detects clusters of impactful news events and measures their sentiment impact. It aggregates headlines from multiple sources (e.g. RSS, news APIs) for the relevant tickers, performs NER and sentiment analysis, and clusters by event type (Regulatory, Earnings, Macro, M&A). It also aligns news timestamps with the current price movement window to gauge pressure.
**Output:**

```json
{
  "agent_name": "news",
  "confidence": 0.88,
  "time_window": {"start": "2025-11-14T10:00:00Z", "end": "2025-11-14T10:15:00Z"},
  "key_finding": "Negative EU regulatory headlines increased sell pressure.",
  "metrics": [
    {"name": "headline_count", "value": 5},
    {"name": "average_sentiment", "value": -0.68}
  ],
  "evidence": [
    {
      "type": "headline",
      "source": "Reuters",
      "timestamp": "2025-11-14T10:03:12Z",
      "title": "EU opens probe into Tesla driver-assist features"
    }
  ]
}
```

Integration: Pulls raw headline data and sentiment (tables `news_headlines`+`news_sentiment` in Postgres), normalizes text, clusters events, and computes an overall news pressure metric for the given window. It provides timestamped evidence entries for the narrative.

### SocialMediaAgent
**Purpose:** Monitors social media (Reddit, Twitter/X) for unusual volume and sentiment shifts about the ticker. It collects cashtag mentions, filters by engagement, and detects spikes in posting volume. It then runs sentiment analysis, extracts rumor/toxic keywords, and aligns any surges to market time windows.
**Output:** Example snippet:

```json
{
  "agent_name": "social",
  "confidence": 0.74,
  "time_window": {"start": "2025-11-14T09:55:00Z", "end": "2025-11-14T10:15:00Z"},
  "key_finding": "5.3× spike in negative posts mentioning 'fraud' and 'probe'.",
  "metrics": [
    {"name": "sentiment_timeseries", "type": "timeseries", "points": [
      {"t": "09:55", "sent": 0.1, "volume": 100},
      {"t": "10:05", "sent": -0.7, "volume": 1200}
    ]},
    {"name": "social_volume_spike_factor", "value": 5.3}
  ],
  "evidence": [
    {
      "type": "post_snapshot",
      "platform": "reddit",
      "timestamp": "2025-11-14T10:06:00Z",
      "engagement": 18000,
      "sample_text": "Rumors about SEC probe into $TSLA autopilot numbers..."
    }
  ]
}
```

Integration: Continuously ingests posts via Reddit and Twitter APIs. It flags anomalous volumes and extreme sentiment swings (both positive and negative) for the fusion stage.

### OptionsFlowAgent
**Purpose:** Interprets institutional options trading behavior. It analyzes the current options chain around the ticker: extracting put/call volumes, open interest changes, implied volatility/skew, large block trades, and constructs an OI vs strike heatmap. The goal is to spot directional bets or unusual positioning by smart money.
**Output:** Sample:

```json
{
  "agent_name": "options",
  "confidence": 0.89,
  "time_window": {"start": "2025-11-14T10:00:00Z", "end": "2025-11-14T10:15:00Z"},
  "key_finding": "Institutions accumulated short-dated puts ahead of news.",
  "metrics": [
    {"name": "put_call_ratio", "value": 1.95},
    {
      "name": "oi_matrix", "type": "matrix",
      "axes": {
        "expiries": ["2025-11-15", "2025-11-22"],
        "strikes": [230, 240, 250]
      },
      "values": [
        [1200, 900, 600],
        [2000, 1500, 900]
      ]
    }
  ],
  "evidence": [
    {
      "type": "block_trade",
      "timestamp": "2025-11-14T10:04:30Z",
      "notional": 4500000,
      "direction": "put-buyer"
    }
  ]
}
```

Integration: Queries the options market data feed and Postgres record of historical options (via the “options_queries” and vector store). It flags large trades and computes skew metrics (PCR, IV surface) to gauge sentiment. Outputs include heatmap-ready data for the UI and evidence of notable trades.

### MacroAgent
**Purpose:** Assesses the impact of global macro events and futures on the stock. It maintains a macro events database (CPI, FOMC, NFP, PMI, etc.) and pulls related news sentiment and futures market moves. For each identified event in or near the time window, it compares current S&P/NASDAQ futures behavior to historical reactions. It computes an expected gap direction, magnitude, and a “macro-tone” sentiment score.
**Output:** For example:

```json
{
  "agent_name": "macro",
  "confidence": 0.83,
  "time_window": {"event": "CPI", "start": "2025-11-14T12:00:00Z", "end": "2025-11-14T13:00:00Z"},
  "key_finding": "Risk-off macro tone ahead of CPI release.",
  "metrics": [
    {"name": "futures_move", "value": -0.6},
    {"name": "historical_gap_mean", "value": -0.8},
    {"name": "macro_sentiment", "value": -0.42}
  ],
  "evidence": [
    {
      "type": "headline",
      "source": "Finnhub",
      "title": "Inflation expected to stay hotter than forecast",
      "timestamp": "2025-11-14T12:12:00Z"
    }
  ]
}
```

Integration: It reads scheduled macro releases and news (via `regulatory_events` and news feeds), fetches relevant S&P/NASDAQ futures data around each event, and applies historical pattern matching. The agent delivers signals like “gap_prediction” used by the Core modules.

### RiskAgent
**Purpose:** Computes a multi-factor risk score for the ticker. It continuously ingests market microstructure data (liquidity, spreads, volatility spikes) and news/regulatory signals. It aggregates various risk categories (liquidity, regulatory, counterparty, FX, infrastructure) into a composite profile.
**Output:** Example:

```json
{
  "agent_name": "risk",
  "confidence": 0.80,
  "key_finding": "Elevated liquidity + regulatory risk during selloff.",
  "metrics": [
    {"name": "liquidity_risk_score", "value": 0.72},
    {"name": "regulatory_risk_score", "value": 0.81},
    {"name": "counterparty_risk_score", "value": 0.30},
    {"name": "fx_risk_score", "value": 0.25},
    {"name": "infra_risk_score", "value": 0.18}
  ],
  "evidence": [
    {
      "type": "spread_spike",
      "timestamp": "2025-11-14T10:05:00Z",
      "value": 3.2,
      "unit": "bps deviation"
    }
  ]
}
```

Integration: Pulls from `market_prices`, `anomalies`, `news_sentiment`, and `regulatory_event` tables. It scores each risk factor in real time and supplies a summary (radar-chart data, if needed) to the fusion stage. It also raises alarms for abnormal risk spikes.

### DB-RAG Agent
**Purpose:** Performs knowledge-base retrieval to provide deep financial context. It leverages the curated document store (ChromaDB + Postgres knowledge base of primers, whitepapers, model descriptions). Unlike the other agents, it focuses on general patterns and historical precedents that might not appear in live data feeds.
**Output:** For example:

```json
{
  "agent_name": "db_rag",
  "confidence": 0.78,
  "key_finding": "Historically, NVDA shows overreaction to regulatory probes.",
  "evidence": [
    {
      "chunk_id": "kb_12899",
      "text": "NVDA tends to show amplified volatility on regulation-related headlines...",
      "source": "knowledge_base/market_microstructure.pdf",
      "score": 0.91
    }
  ],
  "metrics": []
}
```

Integration: It receives the query context and runs a hybrid retrieval: first vector similarity search over 188K Chroma embeddings, plus symbolic filters on 301K Postgres KB entries. It returns high-quality facts and patterns, ensuring deterministic evidence grounding for the narrative. It enriches the final answer with long-term knowledge.

---

## Fusion Layer & Narrative Synthesis

![DB-RAG Agent Pipeline](docs/image/db_rag_agent.png)

After agents finish, uRISK’s FusionNode consolidates their outputs. It treats each agent’s JSON as an independent evidence signal, then merges overlapping insights and resolves conflicts. An attribution engine assigns weights (provenance) to each agent’s claim based on confidence and signal strength. The FusionNode produces a final FusionOutput JSON that lists all participating agents, their confidence scores, the calculated attribution weights, and a synthesized summary of key findings. It also computes an overall confidence metric. For example, a FusionOutput might look like:

```json
{
  "query": {"symbol": "NVDA", "time_window": {"start": "...", "end": "..."}},
  "agents": [
    {"agent_name": "market", "confidence": 0.92, "key_finding": "Liquidity vacuum."},
    {"agent_name": "news",   "confidence": 0.88, "key_finding": "Regulatory headlines."}
    // ... other agents
  ],
  "attribution": {"market": 0.50, "news": 0.30, "social": 0.15, "macro": 0.05},
  "overall_confidence": 0.84,
  "root_cause_summary": "Regulatory headlines + liquidity vacuum."
}
```

This JSON is fully traceable: one can inspect each agent’s input evidence and score. The FusionNode ensures transparency by providing attribution and contradiction detection.

Finally, the NarrativeLayer uses an LLM (Llama 3.1 via Ollama) to transform the structured FusionOutput into human-readable insights. It generates a coherent explanation (often with bullet points) that cites key evidence. For instance, it may produce:

> “A sharp NVDA selloff (–3.2%) was primarily driven by negative EU regulatory news and a liquidity vacuum (confidence 84%). Support: 5 critical headlines (e.g. “EU opens probe into Tesla driver-assist features”) and real-time orderbook depletion.”

This final output integrates all agent findings into a concise report. The pipeline thus ensures every statement is backed by data, combining multi-agent reasoning with LLM fluency.

---

## Validation, Logging & Metrics

uRISK is designed for production robustness. Execution traces and logs (e.g. CLI interactions) demonstrate the workflow. For example, a sample CLI request and the Supervisor actions are logged as:

```json
{"query": "Explain NVDA drop today", "ticker": "NVDA", "start_ts": "...", "end_ts": "..."}
```

SupervisorNode: normalize query, select agents `[market,news,social,options,macro,risk,db-rag]`, build OrchestratorState, dispatch tasks in parallel.

This structured logging (shown above) confirms each stage’s output. Key performance metrics are tracked: average confidence scores per agent/result, number of evidence chunks used (for traceability), and end-to-end latency (target <2s). All module endpoints aim for sub-2-second responses to enable real-time use.

Quality and error handling are built-in: the RAG layer computes contradiction checks and confidence calibration. For instance, the OptionsFlow endpoint enforces “confidence calibration and evidence tagging” to maintain transparency. The system logs any inference errors and flags low-confidence outputs, ensuring reliability. Overall, extensive unit tests and validation (e.g. against historical events) back the system’s predictions.

---

## Visual Diagram References

- **Database & Data Flow:** ![uRISK Database Schema Overview](docs/image/database_schema.png)
- **Macro Gap Forecaster:** (see figure in Macro Gap Forecaster section)
- **LangGraph Orchestration:** ![LangGraph Agent Architecture](docs/image/langgraph_architecture.png)
- **MarketDataAgent:** (see MarketDataAgent section)
- **SocialMediaAgent:** (see SocialMediaAgent section)
- **DB-RAG Agent:** ![DB-RAG Agent Pipeline](docs/image/db_rag_agent.png)

---

## Conclusion

The QuantVerse uRISK platform achieves robust, scalable, and fully auditable financial intelligence. Its multi-stage RAG pipeline is engineered for production readiness: it is modular and low-latency, allowing easy integration of new data sources and analytical capabilities. Crucially, every LLM-based insight is traceable: responses are grounded in verifiable evidence and a confidence/error framework. The LangGraph orchestrator ensures efficient parallel processing and clear provenance of each signal. In sum, uRISK delivers enterprise-grade market analysis by blending sophisticated retrieval, multi-agent reasoning, and advanced LLM synthesis into a coherent, transparent intelligence system.