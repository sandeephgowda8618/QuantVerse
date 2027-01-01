"""The HTTP API. Every endpoint takes an optional replay `day`; without it, the latest loaded day is used."""
import logging
from contextlib import asynccontextmanager
from datetime import date, datetime
from itertools import chain
from pathlib import Path
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from psycopg_pool import PoolTimeout
from pydantic import BaseModel, Field

from .. import accounts, db, ingest, universe
from ..ai import conversations, ollama, retrieval, team
from ..config import settings
from ..ingest import filings, news
from ..replay import NotAvailable, Replay
from ..services import brief as briefs
from ..services import day as days
from ..services import gaps, moves, options, risk
from ..services.report import Evidence, event_evidence
from .accounts import Me, guard, router

log = logging.getLogger(__name__)
WEB = Path(__file__).parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await run_in_threadpool(db.create_schema)      # adds what a newer version needs; changes nothing otherwise
    except (psycopg.OperationalError, PoolTimeout) as e:
        log.error("starting without a database: %s", e)
    yield
    if db.pool.cache_info().currsize:
        db.pool().close()
        db.pool.cache_clear()


app = FastAPI(title="QuantVerse", version="2.0.0", lifespan=lifespan, dependencies=[Depends(guard)],
              description="Replayable market intelligence. Pick a ticker and a past trading day; "
                          "every answer uses only what was public by that day's close.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST"], allow_headers=["*"])
app.include_router(router)


class Problem(BaseModel):
    reason: str
    nearest_date: date | None = None


@app.exception_handler(NotAvailable)
def not_available(_: Request, e: NotAvailable) -> JSONResponse:
    return JSONResponse(Problem(reason=e.reason, nearest_date=e.nearest_date).model_dump(mode="json"), 404)


@app.exception_handler(accounts.Refused)
def refused(_: Request, e: accounts.Refused) -> JSONResponse:
    return JSONResponse({"reason": e.reason}, e.status)


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(PoolTimeout)
def database_down(_: Request, e: Exception) -> JSONResponse:
    log.error("database: %s", e)
    return JSONResponse({"reason": "The database is not reachable. Start it with: docker compose up -d"}, 503)


@app.exception_handler(psycopg.errors.UndefinedTable)
def not_loaded(_: Request, e: Exception) -> JSONResponse:
    return JSONResponse({"reason": "No data is loaded yet. Run: python -m quantverse load"}, 503)


def known(ticker: str) -> str:
    ticker = ticker.upper()
    if ticker not in {a["ticker"] for a in universe.assets()}:
        raise NotAvailable(f"{ticker} is not covered. See /v1/assets for the list.")
    return ticker


Day = Annotated[date | None, Query(description="Replay date. Non-trading days use the session before.")]
MISSING = {404: {"model": Problem, "description": "Not available, with the reason"}}


class Asset(BaseModel):
    ticker: str
    name: str
    kind: str
    sector_etf: str | None
    first_day: date | None
    last_day: date | None
    options_first_day: date | None
    options_last_day: date | None


class Source(BaseModel):
    source: str
    status: str
    finished: datetime | None
    rows: int | None
    detail: str | None


class Job(BaseModel):
    day: date
    kind: str
    status: str
    tries: int
    started: datetime | None
    finished: datetime | None
    result: dict | None
    detail: str | None


class Coverage(BaseModel):
    prices: int
    option_days: int
    events: dict[str, int]
    searchable_events: int
    news_source: str
    sources: list[Source]


class Health(BaseModel):
    database: bool
    signup: bool
    ai: dict[str, bool]


class SearchHit(Evidence):
    ticker: str | None
    snippet: str


class EventText(Evidence):
    ticker: str | None
    text: str
    note: str | None = None


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    ticker: str | None = None
    day: date | None = None
    conversation: UUID | None = Field(None, description="Send the id from an earlier answer to ask a follow-up.")
    full_team: bool = Field(False, description="Put a model in every role: planner, specialists and skeptic too. "
                            "About five times slower and no more accurate on the benchmark; here for comparison.")


class NewsLoaded(BaseModel):
    ticker: str
    day: date
    saved: int


@app.get("/v1/health", tags=["system"])
def health() -> Health:
    try:
        db.query("SELECT 1")
        ok = True
    except (psycopg.OperationalError, PoolTimeout):
        ok = False
    return Health(database=ok, signup=settings.allow_signup, ai=ollama.status())


@app.get("/v1/assets", tags=["system"])
def assets() -> list[Asset]:
    """The covered tickers. `options_last_day` is the latest day with enough unbroken options history to judge."""
    return db.query("""
        SELECT a.ticker, a.name, a.kind, a.sector_etf, p.lo AS first_day, p.hi AS last_day,
               o.lo AS options_first_day, o.hi AS options_last_day
        FROM assets a
        LEFT JOIN (SELECT ticker, min(date) lo, max(date) hi FROM prices GROUP BY 1) p USING (ticker)
        LEFT JOIN (
            SELECT ticker, min(date) lo, max(date) FILTER (WHERE place >= %(enough)s) hi FROM (
                SELECT ticker, date, row_number() OVER (PARTITION BY ticker, run ORDER BY date) AS place FROM (
                    SELECT ticker, date, count(*) FILTER (WHERE hole) OVER (PARTITION BY ticker ORDER BY date) AS run FROM (
                        SELECT ticker, date, date - lag(date) OVER (PARTITION BY ticker ORDER BY date) > %(hole)s AS hole
                        FROM options_daily) a) b) c
            GROUP BY 1) o USING (ticker)
        ORDER BY array_position(ARRAY['index_etf','stock','sector_etf'], a.kind), a.ticker""",
                    {"enough": options.ENOUGH, "hole": options.HOLE})


@app.get("/v1/coverage", tags=["system"])
def coverage() -> Coverage:
    counts = db.query("""SELECT (SELECT count(*) FROM prices) AS prices, (SELECT count(*) FROM options_daily) AS option_days,
                         (SELECT count(embedding) FROM events) AS searchable_events""")[0]
    kinds = {r["kind"]: r["n"] for r in db.query("SELECT kind, count(*) AS n FROM events GROUP BY 1 ORDER BY 1")}
    runs = db.query("SELECT DISTINCT ON (source) source, status, finished, rows, detail FROM load_runs ORDER BY source, id DESC")
    return Coverage(**counts, events=kinds, sources=runs, news_source="Alpaca" if settings.alpaca_api_key else "GDELT")


@app.get("/v1/evaluations", tags=["system"], description="How well each service did when tested against history.")
def evaluations() -> dict[str, dict]:
    return {r["service"]: r["result"] | {"run_at": r["run_at"].isoformat()} for r in db.query("SELECT * FROM evaluations")}


@app.get("/v1/day/{ticker}", tags=["services"], responses=MISSING)
def day_report(ticker: str, day: Day = None) -> days.DayReport:
    return days.report(known(ticker), day)


@app.get("/v1/brief", tags=["services"], responses=MISSING,
         description="Which of the 50 tickers deserve a look, and why. Works for any past day; the first request takes a few seconds.")
def brief(day: Day = None) -> briefs.Brief:
    return briefs.report(day)


@app.get("/v1/jobs", tags=["system"], description="What the background worker did, newest first.")
def jobs(limit: Annotated[int, Query(ge=1, le=100)] = 30) -> list[Job]:
    return db.query("SELECT day, kind, status, tries, started, finished, result, detail FROM jobs ORDER BY day DESC, step LIMIT %s", (limit,))


@app.get("/v1/options/{ticker}", tags=["services"], responses=MISSING)
def options_report(ticker: str, day: Day = None) -> options.OptionsReport:
    return options.report(known(ticker), day)


@app.get("/v1/moves/{ticker}", tags=["services"], responses=MISSING)
def moves_report(ticker: str, day: Day = None) -> moves.MovesReport:
    return moves.report(known(ticker), day)


@app.get("/v1/moves/{ticker}/recent", tags=["services"], responses=MISSING,
         description="The largest moves in the year before the replay date, to jump to.")
def recent_moves(ticker: str, day: Day = None, limit: Annotated[int, Query(ge=1, le=50)] = 10) -> list[moves.BigMove]:
    return moves.recent(known(ticker), day, limit=limit)


@app.get("/v1/gaps/{ticker}", tags=["services"], responses=MISSING)
def gaps_report(ticker: str, day: Day = None) -> gaps.GapsReport:
    return gaps.report(known(ticker), day)


@app.get("/v1/risk/{ticker}", tags=["services"], responses=MISSING)
def risk_report(ticker: str, day: Day = None) -> risk.RiskReport:
    return risk.report(known(ticker), day)


@app.post("/v1/ask", tags=["ai"], responses=MISSING,
          description="Ask in plain words. The answer includes its evidence and every step taken. Send `conversation` to follow up.")
def ask(body: Question, user: Me) -> conversations.Saved:
    return conversations.ask(body.question, known(body.ticker) if body.ticker else None, body.day, body.conversation,
                             team.FULL if body.full_team else None, user.id)


@app.post("/v1/ask/stream", tags=["ai"], responses=MISSING, response_class=StreamingResponse,
          description="The same, as server-sent events: a `step` as each agent finishes something, then one `answer`.")
def ask_stream(body: Question, user: Me) -> StreamingResponse:
    items = conversations.stream(body.question, known(body.ticker) if body.ticker else None, body.day, body.conversation,
                                 team.FULL if body.full_team else None, user.id)
    first = next(items)                                # so a bad question is a normal 404, not a broken stream

    def events():
        try:
            for item in chain([first], items):
                yield f"event: {'step' if isinstance(item, team.Step) else 'answer'}\ndata: {item.model_dump_json()}\n\n"
        except Exception:                              # headers are already sent, so report it inside the stream
            log.exception("team stream failed")
            yield 'event: error\ndata: {"reason": "The team stopped unexpectedly. Please ask again."}\n\n'
    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.get("/v1/conversations/{conversation}", tags=["ai"], responses=MISSING)
def conversation(conversation: UUID, user: Me) -> list[conversations.Saved]:
    return conversations.read(conversation, user.id)


@app.delete("/v1/conversations/{conversation}", tags=["ai"], responses=MISSING, status_code=204)
def forget(conversation: UUID, user: Me) -> None:
    conversations.remove(conversation, user.id)


@app.get("/v1/search", tags=["ai"], responses=MISSING)
def search(q: Annotated[str, Query(min_length=2, max_length=300)], ticker: str = "SPY", day: Day = None,
           limit: Annotated[int, Query(ge=1, le=25)] = 10) -> list[SearchHit]:
    ticker = known(ticker)
    hits = retrieval.search(q, Replay.at(ticker, day), ticker, limit)
    return [SearchHit(**event_evidence(h).model_dump(), ticker=h["ticker"], snippet=h["detail"][:300]) for h in hits]


@app.get("/v1/events/{event_id}", tags=["evidence"], responses=MISSING)
def event(event_id: str) -> EventText:
    found = db.query("SELECT * FROM events WHERE id = %s", (event_id,))
    if not found:
        raise NotAvailable("There is no stored document with that id.")
    e, text, note = found[0], found[0]["detail"], None
    if e["kind"] == "filing" and not text:
        try:
            text = filings.excerpt(e)
            db.execute("UPDATE events SET detail = %s, embedding = NULL WHERE id = %s", (text, event_id))
        except Exception as problem:  # the link still works without the text
            note = str(problem)
    return EventText(**event_evidence(e).model_dump(), ticker=e["ticker"], text=text, note=note)


@app.post("/v1/news/{ticker}", tags=["evidence"], responses=MISSING,
          description="Fetch and store headlines for one ticker and day, so Moves can use them.")
def load_news(ticker: str, day: Day = None) -> NewsLoaded:
    ticker = known(ticker)
    replay = Replay.at(ticker, day)
    try:
        saved = ingest.tracked("news", lambda: news.load(ticker, replay.day))
    except (psycopg.Error, PoolTimeout):
        raise
    except Exception as e:
        raise HTTPException(502, f"Headlines could not be fetched: {e}") from e
    return NewsLoaded(ticker=ticker, day=replay.day, saved=saved)


@app.get("/{path:path}", include_in_schema=False)
def web(path: str) -> FileResponse:
    """The built web app, if there is one. Its pages are routes inside one document, so unknown paths get that document."""
    file = (WEB / path).resolve()
    if path.startswith("v1/") or not (WEB / "index.html").is_file():
        raise HTTPException(404, "Not found")
    if file.is_file() and file.is_relative_to(WEB.resolve()):
        built = path.startswith("assets/")             # these names change with their content
        return FileResponse(file, headers={"Cache-Control": "public, max-age=31536000, immutable" if built else "no-cache"})
    if "." in Path(path).name:
        raise HTTPException(404, "Not found")
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
