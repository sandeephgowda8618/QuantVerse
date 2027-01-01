"""Loading data. Each source records its run, and rerunning any of them is safe."""
import logging
from collections.abc import Callable

from .. import db, universe

log = logging.getLogger(__name__)


def tracked(source: str, load: Callable[[], int]) -> int:
    run = db.query("INSERT INTO load_runs (source) VALUES (%s) RETURNING id", (source,))[0]["id"]
    try:
        rows = load()
    except Exception as e:
        db.execute("UPDATE load_runs SET finished = now(), status = 'failed', detail = %s WHERE id = %s", (str(e), run))
        raise
    db.execute("UPDATE load_runs SET finished = now(), status = 'ok', rows = %s WHERE id = %s", (rows, run))
    log.info("%s: %s rows", source, f"{rows:,}")
    return rows


def prepare() -> None:
    db.create_schema()
    db.upsert("assets", universe.assets(), ("ticker",))
