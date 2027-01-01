"""US inflation and jobs releases (FRED/ALFRED) and Federal Reserve statements."""
import csv
import html
import io
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time

from .. import db
from ..market_calendar import NEW_YORK
from . import http

DAY = 86_400
# Rate decisions made outside the published meeting schedule: nobody could plan for these.
EMERGENCY = {date(2007, 8, 17), date(2008, 1, 22), date(2008, 10, 8), date(2019, 10, 11), date(2020, 3, 3), date(2020, 3, 15),
             date(2020, 3, 23)}


def _release_days(release_id: int, pick_last: bool) -> list[date]:
    """One release per month. ALFRED also lists annual revisions, which come before CPI and after jobs."""
    text = http.get("https://alfred.stlouisfed.org/release/downloaddates",
                    {"rid": release_id, "ff": "txt"}, max_age=DAY)
    body = text[text.index("Release Dates Notes"):]
    months: dict[tuple, list[date]] = {}
    for d in sorted({date.fromisoformat(x) for x in re.findall(r"^\s*(\d{4}-\d\d-\d\d)\s*$", body, re.M)}):
        if d.year >= 2007:
            months.setdefault((d.year, d.month), []).append(d)
    return [days[-1 if pick_last else 0] for days in months.values()]


def _series(name: str) -> dict[date, float]:
    text = http.get("https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": name}, max_age=DAY)
    return {date.fromisoformat(d): float(v) for d, v in list(csv.reader(io.StringIO(text)))[1:] if v not in ("", ".")}


def _at(day: date, hour: int, minute: int) -> datetime:
    return datetime.combine(day, time(hour, minute), NEW_YORK)


def _month_before(day: date, back: int = 1) -> date:
    index = day.year * 12 + day.month - 1 - back
    return date(index // 12, index % 12 + 1, 1)


def _cpi() -> tuple[list[dict], list[dict]]:
    # Not seasonally adjusted: this series is never revised, so today's file shows what was published then.
    level = _series("CPIAUCNS")

    def yearly(month: date) -> float | None:
        a, b = level.get(month), level.get(date(month.year - 1, month.month, 1))
        return (a / b - 1) * 100 if a and b else None

    events, calendar = [], []
    for day in _release_days(10, pick_last=True):
        at = _at(day, 8, 30)
        calendar.append(dict(kind="cpi", release_at=at))
        month = _month_before(day)
        now, before = yearly(month), yearly(_month_before(day, 2))
        if now is None:
            continue
        change = "" if before is None else f", compared with {before:.1f}% the month before"
        events.append(dict(
            id=f"cpi-{day}", kind="cpi", ticker=None, occurred_at=at,
            title=f"US inflation for {month:%B %Y}: {now:.1f}% year on year",
            detail=f"The Consumer Price Index rose {now:.1f}% over 12 months{change} (not seasonally adjusted).",
            source="BLS via FRED", url="https://fred.stlouisfed.org/series/CPIAUCNS",
            payload=dict(yoy=round(now, 2), previous=before and round(before, 2))))
    return events, calendar


def _jobs() -> tuple[list[dict], list[dict]]:
    rate = _series("UNRATENSA")
    events, calendar = [], []
    for day in _release_days(50, pick_last=False):
        at = _at(day, 8, 30)
        calendar.append(dict(kind="jobs", release_at=at))
        month = _month_before(day)
        now, year_ago = rate.get(month), rate.get(date(month.year - 1, month.month, 1))
        if now is None:
            continue
        change = "" if year_ago is None else f", compared with {year_ago:.1f}% a year earlier"
        events.append(dict(
            id=f"jobs-{day}", kind="jobs", ticker=None, occurred_at=at,
            title=f"US jobs report for {month:%B %Y}: unemployment {now:.1f}% (not seasonally adjusted)",
            detail=f"Unemployment was {now:.1f}%{change}, before seasonal adjustment. The headline rate is adjusted, and revised later. "
                   "Payroll counts are left out because later revisions would leak in.",
            source="BLS via FRED", url="https://fred.stlouisfed.org/series/UNRATENSA",
            payload=dict(unemployment=now, year_ago=year_ago)))
    return events, calendar


def _statement(url: str) -> str:
    page = http.get(url)
    article = page[page.index('id="article"'):] if 'id="article"' in page else page
    paragraphs = [html.unescape(re.sub(r"<[^>]+>|\s+", " ", p)) for p in re.findall(r"<p[^>]*>(.*?)</p>", article, re.S)]
    text = [re.sub(r"\s+", " ", p).strip() for p in paragraphs]
    end = next((i for i, p in enumerate(text) if re.match(r"(Voting for|For media|Last Update)", p)), len(text))
    text = [re.sub(r"^(For (immediate )?release.*?)?(Share\s*)?(-->\s*)+", "", p) for p in text[:end]]
    return "\n".join(p for p in text if len(p) > 60 and not p.startswith("For release"))


def _fomc() -> tuple[list[dict], list[dict]]:
    base = "https://www.federalreserve.gov"
    pages = [http.get(f"{base}/monetarypolicy/fomccalendars.htm", max_age=DAY)]
    for year in range(2007, date.today().year - 5):
        pages.append(http.get(f"{base}/monetarypolicy/fomchistorical{year}.htm", max_age=30 * DAY))
    links = {m[2]: m[1] for p in pages for m in re.finditer(
        r'href="(/newsevents/(?:pressreleases/monetary|press/monetary/)(\d{8})a\.htm)"', p)}
    links["20081216"] = "/newsevents/pressreleases/monetary20081216b.htm"  # the one statement not filed as "a"
    with ThreadPoolExecutor(6) as workers:
        texts = dict(zip(links, workers.map(lambda link: _statement(base + link), links.values()), strict=True))
    events, calendar = [], []
    for stamp, link in sorted(links.items()):
        day = datetime.strptime(stamp, "%Y%m%d").date()
        text = texts[stamp]
        if not re.search(r"federal funds rate|discount rate|Committee decided", text):
            continue
        at = _at(day, 14, 0) if day not in EMERGENCY else _at(day, 17 if day.weekday() == 6 else 10, 0)
        target = re.search(r"target range for the federal funds rate (?:at|to|by)[^.;]{0,80}?percent", text)
        events.append(dict(
            id=f"fomc-{day}", kind="fomc", ticker=None, occurred_at=at,
            title=f"Federal Reserve statement, {day:%d %B %Y}" + (" (emergency)" if day in EMERGENCY else ""),
            detail=text[:4000], source="Federal Reserve", url=base + link,
            payload=dict(scheduled=day not in EMERGENCY, decision=target[0] if target else None)))
        if day not in EMERGENCY:
            calendar.append(dict(kind="fomc", release_at=at))
    return events, calendar


def load() -> int:
    from psycopg.types.json import Jsonb
    total = 0
    for source in (_cpi, _jobs, _fomc):
        events, calendar = source()
        total += db.upsert("events", [e | {"payload": Jsonb(e["payload"])} for e in events], ("id",))
        db.upsert("calendar", calendar, ("kind", "release_at"))
    return total
