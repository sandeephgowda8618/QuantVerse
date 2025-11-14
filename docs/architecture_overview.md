# QuantVerse uRISK Architecture Overview

QuantVerse uRISK is a CLI-first, multi-agent financial intelligence platform. It combines real-time data collection, AI-powered analysis, and a professional terminal interface. This document explains the high-level architecture and how the main components interact.

---

## System Diagram

```
[User/CLI]
   │
   ▼
[Main Entry (main.py)]
   │
   ▼
[uRISK CLI (cli/urisk_cli.py)]
   │
   ▼
[LangGraph Orchestrator]
   │
   ├── Market Agent
   ├── News Agent
   ├── Social Agent
   ├── Options Agent
   ├── Macro Agent
   ├── Risk Agent
   └── DB-RAG Agent
   │
   ▼
[Database Layer]
   ├── PostgreSQL (core data)
   ├── ChromaDB (vector search)
   └── Redis (cache)
```

---

## Data Flow

1. **User runs the CLI** and enters a command (e.g., `explain NVDA`).
2. **CLI parses the command** and calls the orchestrator.
3. **Orchestrator dispatches tasks** to specialized agents (market, news, etc.).
4. **Agents fetch and analyze data** from APIs and the database.
5. **Results are combined** and scored for confidence and attribution.
6. **CLI displays a rich, structured summary** to the user.

---

## Key Principles
- **CLI-first:** All workflows are accessible from the terminal.
- **Multi-agent:** Each agent is specialized for a type of financial intelligence.
- **Data-driven:** All insights are grounded in real data, not just LLM guesses.
- **Extensible:** Easy to add new agents or data sources.

See the other docs for deep dives into each component.
