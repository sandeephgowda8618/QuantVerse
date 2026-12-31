"""The background worker. After each session it refreshes the data, checks it, and writes the brief.

The queue is a Postgres table. A job is claimed for a limited time; if the worker dies, the claim runs out and
the job runs again. Every job is safe to repeat.
"""
import logging
import os
import socket
import threading
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

from psycopg.types.json import Jsonb

from . import db, ingest
from .ai import ollama, retrieval
from .ingest import filings, macro, prices, results, snapshots
from .services import brief

log = logging.getLogger(__name__)
LEASE = timedelta(minutes=5)
MAX_TRIES = 3
NAME = f"{socket.gethostname()}-{os.getpid()}"


class Skip(Exception):
    """Nothing to do, and trying again won't help."""


def _snapshot(day: date) -> dict:
    try:
        return {"tickers": snapshots.load(day)}
    except snapshots.TooLate as e:
        raise Skip(str(e)) from e


def _embeddings(day: date) -> dict:
    if not ollama.status()["embeddings"]:
        raise Skip("Ollama is off. Word search still works; new documents get vectors next time.")
    return {"rows": retrieval.embed_missing()}


def _brief(day: date) -> dict:
    b = brief.save(day)
    return {"headline": b.headline, "picks": [p.ticker for p in b.picks]}


def quality(day: date) -> dict:
    """Checks on what is stored. Problems are reported, never silently repaired."""
    checks = {
        "tickers without a price for the day": db.query(
            "SELECT ticker FROM assets a WHERE NOT EXISTS (SELECT 1 FROM prices p WHERE p.ticker = a.ticker AND p.date = %s)", (day,)),
        "impossible prices": db.query(
            "SELECT ticker, date FROM prices WHERE low > high OR low <= 0 OR close > high * 1.001 OR close < low * .999 LIMIT 20"),
        "daily moves over 60%": db.query(
            "SELECT ticker, date FROM (SELECT ticker, date, adj_close / lag(adj_close) OVER (PARTITION BY ticker ORDER BY date) - 1 AS r "
            "FROM prices) x WHERE abs(r) > .6 LIMIT 20"),
        "documents dated in the future": db.query("SELECT id FROM events WHERE occurred_at > now() LIMIT 20"),
        "results filed before their quarter ended": db.query(
            "SELECT ticker, period_end FROM results WHERE filed_at::date <= period_end LIMIT 20"),
    }
    problems = {name: [" ".join(str(v) for v in r.values()) for r in rows] for name, rows in checks.items() if rows}
    return {"checks": len(checks), "problems": problems}


# In order: each job waits until the ones before it, for the same day, have finished or given up.
DAILY: dict[str, Callable[[date], dict]] = {
    "snapshot": _snapshot,
    "prices": lambda _: {"rows": prices.load()},   # all of it: dividends and splits rewrite old adjusted prices
    "macro": lambda _: {"rows": macro.load()},
    "filings": lambda _: {"rows": filings.load()}, "results": lambda _: {"rows": results.load()},
    "embeddings": _embeddings, "quality": quality, "brief": _brief,
}


def enqueue(day: date) -> int:
    """Queue the day's jobs. Asking twice changes nothing."""
    return sum(db.execute("INSERT INTO jobs (day, step, kind) VALUES (%s, %s, %s) ON CONFLICT (day, kind) DO NOTHING", (day, n, kind))
               for n, kind in enumerate(DAILY))


def claim() -> dict | None:
    """Take the next job that is ready, including one abandoned by a worker that died."""
    db.execute("UPDATE jobs SET status = 'failed', detail = 'The worker stopped during this job, too many times.', finished = now() "
               "WHERE status = 'running' AND lease_until < now() AND tries >= %s", (MAX_TRIES,))
    rows = db.query("""
        UPDATE jobs SET status = 'running', worker = %s, tries = tries + 1, started = now(), lease_until = now() + %s
        WHERE id = (SELECT id FROM jobs j
                    WHERE ((status = 'queued' AND run_after <= now()) OR (status = 'running' AND lease_until < now()))
                      AND NOT EXISTS (SELECT 1 FROM jobs b WHERE b.day = j.day AND b.step < j.step AND b.status IN ('queued', 'running'))
                    ORDER BY day, step LIMIT 1 FOR UPDATE SKIP LOCKED)
        RETURNING id, day, kind, tries""", (NAME, LEASE))
    return rows[0] if rows else None


def _keep_claim(job: dict, stop: threading.Event) -> None:
    while not stop.wait(LEASE.total_seconds() / 5):
        db.execute("UPDATE jobs SET lease_until = now() + %s WHERE id = %s AND worker = %s", (LEASE, job["id"], NAME))


def work(job: dict) -> str:
    """Run one job and record how it ended."""
    stop = threading.Event()
    threading.Thread(target=_keep_claim, args=(job, stop), daemon=True).start()
    status, detail, wait = "done", None, timedelta()
    try:
        result = DAILY[job["kind"]](job["day"])
    except Skip as e:
        status, detail, result = "skipped", str(e), None
    except Exception as e:
        log.exception("%s for %s failed", job["kind"], job["day"])
        status, detail, result = ("failed" if job["tries"] >= MAX_TRIES else "queued"), str(e)[:500], None
        wait = timedelta(minutes=2 ** job["tries"])
    finally:
        stop.set()
    db.execute("UPDATE jobs SET status = %s, detail = %s, result = %s, run_after = now() + %s, lease_until = NULL, "
               "finished = CASE WHEN %s = 'queued' THEN NULL ELSE now() END WHERE id = %s AND worker = %s",
               (status, detail, Jsonb(result) if result else None, wait, status, job["id"], NAME))
    log.info("%s for %s: %s %s", job["kind"], job["day"], status, detail or result or "")
    return status


def run(once: bool = False, stop: threading.Event | None = None) -> None:
    """Queue each finished session and work through it. With `once`, stop when nothing is ready."""
    ingest.prepare()
    stop = stop or threading.Event()
    while not stop.is_set():
        try:
            enqueue(snapshots.finished_session(datetime.now(UTC)))
            job = claim()
        except Exception:
            if once:
                raise
            log.exception("the queue is not reachable, trying again shortly")
            stop.wait(30)
            continue
        if job:
            work(job)
        elif once:
            return
        else:
            stop.wait(60)

