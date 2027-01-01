"""Search over stored events: meaning (vectors) and exact words (full text), merged by rank.

Newer documents get a boost that fades over about a year, so a question about "the Fed" finds the current one.
"""
from .. import db
from ..replay import Replay
from . import ollama

BATCH = 128


def _vector(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


def embed_missing() -> int:
    done = 0
    while rows := db.query("SELECT id, title, detail FROM events WHERE embedding IS NULL ORDER BY id LIMIT %s", (BATCH,)):
        vectors = ollama.embed([f"search_document: {r['title']}\n{r['detail'][:1500]}" for r in rows])
        with db.connection() as conn, conn.cursor() as cur:
            cur.executemany("UPDATE events SET embedding = %s::vector WHERE id = %s",
                            [(_vector(v), r["id"]) for v, r in zip(vectors, rows, strict=True)])
        done += len(rows)
    return done


def search(text: str, replay: Replay, ticker: str | None = None, limit: int = 6) -> list[dict]:
    """Best matches public by the replay cutoff. Works on words alone when Ollama is off.

    A reranking model was tried and removed: it ignores dates, so the newest filing of the right kind reached the
    top 4 in 43% of 120 searches, against 100% without it.
    """
    try:
        vector = _vector(ollama.embed([f"search_query: {text}"], timeout=15)[0])
    except ollama.Unavailable:
        vector = None
    return db.query("""
        WITH visible AS (
            SELECT *, exp(-extract(epoch FROM %(cutoff)s - occurred_at) / 31536000) AS fresh
            FROM events WHERE occurred_at <= %(cutoff)s AND (ticker IS NULL OR ticker = %(ticker)s)
        ), by_meaning AS (
            SELECT id, row_number() OVER (ORDER BY (embedding <=> %(vector)s::vector) - 0.1 * fresh) AS r FROM visible
            WHERE %(vector)s::text IS NOT NULL AND embedding IS NOT NULL ORDER BY r LIMIT 40
        ), by_words AS (
            SELECT id, row_number() OVER (ORDER BY ts_rank(tsv, q) * (1 + fresh) DESC, occurred_at DESC) AS r
            FROM visible, to_tsquery('english', %(words)s) q WHERE tsv @@ q ORDER BY r LIMIT 40
        )
        SELECT id, kind, ticker, occurred_at, title, detail, source, url, payload,
               coalesce(1.0/(60+m.r), 0) + coalesce(1.0/(60+w.r), 0) AS score
        FROM by_meaning m FULL JOIN by_words w USING (id) JOIN events USING (id)
        ORDER BY score DESC, occurred_at DESC LIMIT %(limit)s""",
        {"cutoff": replay.cutoff, "ticker": ticker, "vector": vector, "limit": limit, "words": _words(text)})


def _words(text: str) -> str:
    """Any-word query; Postgres drops the common ones."""
    terms = ["".join(c for c in w if c.isalnum()) for w in text.split()]
    return " | ".join(t for t in terms if len(t) > 2) or "none"
