# Database Layer: PostgreSQL, ChromaDB, Redis

QuantVerse uRISK uses a layered database approach to store, search, and cache financial data. Each database serves a specific purpose in the system.

---

## 1. PostgreSQL (Relational Database)
- **Purpose:** Stores all raw and processed financial data (prices, fundamentals, news, etc.).
- **Tables:** `market_data`, `technical_indicators`, `fundamental_data`, `news_intelligence`, and more.
- **Usage:** Agents and pipelines read/write here for structured queries and analysis.

## 2. ChromaDB (Vector Database)
- **Purpose:** Enables semantic search—finds relevant information even if the exact words don’t match.
- **How:** Text data is embedded into vectors; queries are matched by meaning, not just keywords.
- **Usage:** Used by the DB-RAG agent and for advanced user queries.

## 3. Redis (Cache)
- **Purpose:** Caches popular queries and recent results for speed.
- **Usage:** Reduces load on the main database and speeds up repeated queries.

---

## For Students
- See `backend/db/` for schema and handlers.
- Try querying the database directly to see what data is available.
- Learn about vector search by experimenting with ChromaDB queries.
