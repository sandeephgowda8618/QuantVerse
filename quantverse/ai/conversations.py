"""Keeps every answer with its trace, and hands follow-up questions the ones before."""
from collections.abc import Iterator
from datetime import date, datetime
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from pydantic import BaseModel

from .. import db
from ..replay import NotAvailable
from . import team


class Listed(BaseModel):
    conversation: UUID
    question: str
    short: str
    day: date
    questions: int
    at: datetime


class Saved(BaseModel):
    id: UUID
    conversation: UUID
    answer: team.TeamAnswer


def stream(question: str, ticker: str | None = None, day: date | None = None, conversation: UUID | None = None,
           setup: team.Setup | None = None, user: UUID | None = None) -> Iterator[team.Step | Saved]:
    rows = db.query("SELECT question, context, answer->>'day' AS day FROM answers WHERE conversation = %s "
                    "AND user_id IS NOT DISTINCT FROM %s ORDER BY created_at", (conversation, user)) if conversation else []
    if conversation and not rows:
        raise NotAvailable("There is no stored conversation with that id.")
    # `context` already folds in what earlier follow-ups kept, so the last row is enough.
    history = [rows[-1]["context"]] if rows else []
    day = day or (date.fromisoformat(rows[-1]["day"]) if rows else None)
    conversation = conversation or uuid4()
    for item in team.stream(question, ticker, day, history, setup):
        if isinstance(item, team.Step):
            yield item
            continue
        saved = db.query("INSERT INTO answers (conversation, question, context, answer, user_id) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                         (conversation, question, item.subject, Jsonb(item.model_dump(mode="json")), user))
        yield Saved(id=saved[0]["id"], conversation=conversation, answer=item)


def ask(question: str, ticker: str | None = None, day: date | None = None, conversation: UUID | None = None,
        setup: team.Setup | None = None, user: UUID | None = None) -> Saved:
    *_, saved = stream(question, ticker, day, conversation, setup, user)
    return saved


def read(conversation: UUID, user: UUID | None = None) -> list[Saved]:
    rows = db.query("SELECT id, conversation, answer FROM answers WHERE conversation = %s AND user_id IS NOT DISTINCT FROM %s "
                    "ORDER BY created_at", (conversation, user))
    if not rows:
        raise NotAvailable("There is no stored conversation with that id.")
    return [Saved(**r) for r in rows]


def listing(user: UUID, limit: int = 50) -> list[Listed]:
    """One line per conversation, newest first: how it began, and its latest answer."""
    return [Listed(**r) for r in db.query("""
        SELECT conversation, (array_agg(question ORDER BY created_at))[1] AS question, count(*) AS questions, max(created_at) AS at,
               (array_agg(answer->>'short' ORDER BY created_at))[1] AS short, (array_agg(answer->>'day' ORDER BY created_at))[1] AS day
        FROM answers WHERE user_id = %s GROUP BY conversation ORDER BY at DESC LIMIT %s""", (user, limit))]


def remove(conversation: UUID, user: UUID) -> None:
    if not db.execute("DELETE FROM answers WHERE conversation = %s AND user_id = %s", (conversation, user)):
        raise NotAvailable("There is no stored conversation with that id.")
