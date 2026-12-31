"""Postgres access: one pool, explicit SQL, errors never swallowed."""
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cache
from pathlib import Path

import pandas as pd
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import settings

_current: ContextVar[Connection | None] = ContextVar("connection", default=None)


@cache
def pool() -> ConnectionPool:
    return ConnectionPool(settings.database_url, min_size=1, max_size=10, timeout=5, open=True,
                          kwargs={"row_factory": dict_row})


@contextmanager
def connection() -> Iterator[Connection]:
    """Reuse the surrounding transaction if there is one, otherwise borrow a connection."""
    if (conn := _current.get()) is not None:
        yield conn
        return
    with pool().connection() as conn:
        token = _current.set(conn)
        try:
            yield conn
        finally:
            _current.reset(token)


def query(sql: str, params: Sequence | dict = ()) -> list[dict]:
    with connection() as conn:
        return conn.execute(sql, params).fetchall()


def frame(sql: str, params: Sequence | dict = ()) -> pd.DataFrame:
    with connection() as conn:
        cur = conn.execute(sql, params)
        return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def execute(sql: str, params: Sequence | dict = ()) -> int:
    with connection() as conn:
        return conn.execute(sql, params).rowcount


def upsert(table: str, rows: Sequence[dict], key: Sequence[str], update: bool = True) -> int:
    """Insert rows; on a key clash, update them (or leave them alone)."""
    if not rows:
        return 0
    cols = list(rows[0])
    rest = [c for c in cols if c not in key]
    action = "DO UPDATE SET " + ", ".join(f"{c}=EXCLUDED.{c}" for c in rest) if update and rest else "DO NOTHING"
    sql = (f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(f'%({c})s' for c in cols)}) "
           f"ON CONFLICT ({', '.join(key)}) {action}")
    with connection() as conn, conn.cursor() as cur:
        cur.executemany(sql, rows)
    return len(rows)


def create_schema() -> None:
    # The API and the worker may both start with an old schema; the lock makes them take turns.
    execute_script("SELECT pg_advisory_xact_lock(720431);\n" + Path(__file__).with_name("schema.sql").read_text())


def execute_script(sql: str) -> None:
    with connection() as conn:
        conn.execute(sql)
