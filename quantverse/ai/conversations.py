"""Keeps every answer with its trace, and hands follow-up questions the ones before."""
from collections.abc import Iterator
from datetime import date
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb
from pydantic import BaseModel

from .. import db
from ..replay import NotAvailable
from . import team


class Saved(BaseModel):
    id: UUID
    conversation: UUID
    answer: team.TeamAnswer


def stream(question: str, ticker: str | None = None, day: date | None = None, conversation: UUID | None = None,
           setup: team.Setup | None = None) -> Iterator[team.Step | Saved]:
    rows = db.query("SELECT question, context, answer->>'day' AS day FROM answers WHERE conversation = %s ORDER BY created_at",
                    (conversation,)) if conversation else []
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
        saved = db.query("INSERT INTO answers (conversation, question, context, answer) VALUES (%s, %s, %s, %s) RETURNING id",
                         (conversation, question, item.subject, Jsonb(item.model_dump(mode="json"))))
        yield Saved(id=saved[0]["id"], conversation=conversation, answer=item)


def ask(question: str, ticker: str | None = None, day: date | None = None, conversation: UUID | None = None,
        setup: team.Setup | None = None) -> Saved:
    *_, saved = stream(question, ticker, day, conversation, setup)
    return saved


def read(conversation: UUID) -> list[Saved]:
    rows = db.query("SELECT id, conversation, answer FROM answers WHERE conversation = %s ORDER BY created_at", (conversation,))
    if not rows:
        raise NotAvailable("There is no stored conversation with that id.")
    return [Saved(**r) for r in rows]
