# API Usage (for Reference)

QuantVerse uRISK is CLI-first, but the backend can also expose REST API endpoints for programmatic access. This is useful for integration, automation, or building your own UI.

---

## Example Endpoints
| Endpoint                | Method | Purpose                                 |
|-------------------------|--------|-----------------------------------------|
| /urisk/analyze          | POST   | Unified analysis (all agents)           |
| /urisk/health           | GET    | System health check                     |
| /urisk/agents           | GET    | List available agents                   |
| /member3/macro-gap      | POST   | Macro gap forecasting                   |

---

## Example Request
```bash
curl -X POST http://localhost:8001/urisk/analyze \
  -H 'Content-Type: application/json' \
  -d '{"query": "Explain NVDA drop today"}'
```

---

## For Students
- The CLI is the main interface, but you can explore the API for automation.
- See `backend/app.py` and `backend/routes/` for API code.
- You can extend the API to add new endpoints or features.
