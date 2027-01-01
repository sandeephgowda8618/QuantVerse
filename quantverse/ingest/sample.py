"""The sample in sample/: index ETFs through the 2020 crash, from openly licensed or public-domain sources only."""
import json
import shutil
from datetime import date
from pathlib import Path

import duckdb
from psycopg.types.json import Jsonb

from .. import db, universe
from ..config import settings
from . import options

FOLDER = Path(__file__).parents[2] / "sample"
FIRST, LAST = date(2016, 1, 1), date(2020, 6, 30)
CHAINS_FROM = date(2020, 1, 15)


def build() -> None:
    """Rebuild sample/ from a full installation."""
    FOLDER.mkdir(exist_ok=True)
    con = duckdb.connect()
    for t in universe.OPTION_TICKERS:
        source = settings.options_dir / t.lower()
        con.execute(f"""COPY (SELECT date::DATE AS date, open, high, low, close,
            coalesce(adjusted_close, close) AS adj_close, volume
            FROM '{source}/underlying_prices.parquet' WHERE date BETWEEN '{FIRST}' AND '{LAST}' ORDER BY date)
            TO '{FOLDER}/prices_{t}.parquet' (COMPRESSION zstd)""")
    con.execute(f"""COPY (SELECT * FROM '{settings.options_dir}/spy/options_2020.parquet'
        WHERE date BETWEEN '{CHAINS_FROM}' AND '2020-04-15' AND (volume > 0 OR open_interest > 500))
        TO '{FOLDER}/options_SPY_2020.parquet' (COMPRESSION zstd, COMPRESSION_LEVEL 15)""")
    daily = db.frame("SELECT * FROM options_daily WHERE date BETWEEN %s AND %s ORDER BY ticker, date", (FIRST, LAST))
    con.register("daily", daily)
    con.execute(f"COPY daily TO '{FOLDER}/options_daily.parquet' (COMPRESSION zstd)")
    events = db.query("SELECT id, kind, occurred_at, title, detail, source, url, payload FROM events WHERE ticker IS NULL "
                      "AND occurred_at BETWEEN %s AND %s ORDER BY occurred_at", (FIRST, LAST))
    calendar = db.query("SELECT kind, release_at FROM calendar WHERE release_at BETWEEN %s AND %s ORDER BY 2, 1",
                        (FIRST, date(2020, 12, 31)))
    (FOLDER / "events.json").write_text(json.dumps({"events": events, "calendar": calendar}, default=str, indent=1))


def load() -> int:
    total = 0
    for t in universe.OPTION_TICKERS:
        rows = duckdb.sql(f"SELECT * FROM '{FOLDER}/prices_{t}.parquet'").df()
        rows["date"] = rows["date"].dt.date
        total += db.upsert("prices", [dict(ticker=t, source="options-dataset-hist") | r for r in rows.to_dict("records")],
                           ("ticker", "date"), update=False)
    daily = duckdb.sql(f"SELECT * FROM '{FOLDER}/options_daily.parquet'").df()
    daily["date"] = daily["date"].dt.date
    total += db.upsert("options_daily", daily.astype(object).where(daily.notna(), None).to_dict("records"), ("ticker", "date"),
                       update=False)
    stored = json.loads((FOLDER / "events.json").read_text())
    total += db.upsert("events", [e | {"ticker": None, "payload": Jsonb(e["payload"])} for e in stored["events"]], ("id",),
                       update=False)
    db.upsert("calendar", stored["calendar"], ("kind", "release_at"))
    if not options.chain_files("SPY"):
        target = settings.options_dir / "spy"
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy(FOLDER / "options_SPY_2020.parquet", target / "options_2020.parquet")
    return total
