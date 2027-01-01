"""Headlines for one ticker and day: Alpaca when a key is set, otherwise GDELT."""
import hashlib
import json
import re
from datetime import UTC, date, datetime, timedelta

from psycopg.types.json import Jsonb

from .. import db, universe
from ..config import settings
from ..market_calendar import close_of
from . import http


def _alpaca(ticker: str, start: datetime, end: datetime) -> list[dict]:
    body = json.loads(http.get(
        "https://data.alpaca.markets/v1beta1/news",
        {"symbols": ticker, "start": start.isoformat(), "end": end.isoformat(), "limit": 50, "sort": "asc"},
        {"APCA-API-KEY-ID": settings.alpaca_api_key, "APCA-API-SECRET-KEY": settings.alpaca_secret_key}))
    return [dict(title=n["headline"], detail=n.get("summary") or "", url=n["url"], source=n.get("source") or "Alpaca",
                 at=datetime.fromisoformat(n["created_at"].replace("Z", "+00:00"))) for n in body["news"]]


def _tidy(title: str) -> str:
    """GDELT puts spaces around punctuation: "$460 . 00" and "( BA )"."""
    title = re.sub(r"(?<=\d) ([.,]) (?=\d)", r"\1", title.strip())
    return re.sub(r"\s+([.,:;!?%)])", r"\1", re.sub(r"([($])\s+", r"\1", title))


def _gdelt(name: str, start: datetime, end: datetime) -> list[dict]:
    def stamp(t: datetime) -> str:
        return t.astimezone(UTC).strftime("%Y%m%d%H%M%S")
    text = http.get("https://api.gdeltproject.org/api/v2/doc/doc", {
        "query": f'"{name}" (stock OR shares) sourcelang:english', "mode": "artlist", "format": "json",
        "maxrecords": 40, "sort": "hybridrel", "startdatetime": stamp(start), "enddatetime": stamp(end)})
    if not text.lstrip().startswith("{"):
        raise RuntimeError(f"GDELT refused the request: {text.strip()[:120]}")
    return [dict(title=_tidy(a["title"]), detail="", url=a["url"], source=a["domain"],
                 at=datetime.strptime(a["seendate"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC))
            for a in json.loads(text, strict=False).get("articles", [])]


def load(ticker: str, day: date) -> int:
    """Save headlines published between the previous close and this day's close."""
    start, end = close_of(day - timedelta(days=4 if day.weekday() == 0 else 1)), close_of(day)
    name = {a["ticker"]: a["name"] for a in universe.assets()}[ticker]
    if settings.alpaca_api_key:
        found = _alpaca(ticker, start, end)
    elif day < date(2017, 1, 1):
        raise RuntimeError("GDELT headlines start in 2017. Earlier news needs a free Alpaca key.")
    else:
        found = _gdelt(name, start, end)
    unique = {n["title"].lower(): n for n in reversed(found) if name.split()[0].lower() in n["title"].lower()
              or ticker in n["title"] or settings.alpaca_api_key}
    return db.upsert("events", [
        dict(id="news-" + hashlib.sha256(f"{ticker}{n['url']}".encode()).hexdigest()[:20], kind="news",
             ticker=ticker, occurred_at=n["at"], title=n["title"], detail=n["detail"], source=n["source"],
             url=n["url"], payload=Jsonb({})) for n in unique.values()], ("id",), update=False)
