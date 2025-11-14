# Data Ingestion Pipelines

The data ingestion pipelines are responsible for collecting, cleaning, and storing financial data from external APIs into the system’s databases. This is the foundation for all analysis in QuantVerse uRISK.

---

## How It Works
- **APIs Used:** Alpha Vantage, Polygon, Finnhub, Tiingo, Yahoo, and more.
- **Pipelines:** Python scripts that fetch data, handle API key rotation, and validate results.
- **Error Handling:** Retries, logging, and fallback logic ensure robust data collection.
- **Storage:** Data is written to PostgreSQL for structured storage and ChromaDB for semantic search.

---

## Key Features
- **Automatic API Key Rotation:** Avoids hitting rate limits.
- **Checkpointing:** Can resume from last successful point after failure.
- **Data Validation:** Ensures no corruption or missing values.
- **Logging:** All actions and errors are logged for auditability.

---

## For Students
- See `data_collection_pipeline/` for pipeline scripts.
- Try running a pipeline and inspecting the database tables.
- Experiment with adding a new data source or endpoint.
