"""Revenue, profit and earnings per share, as first reported to the SEC."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time

from .. import db, universe
from ..market_calendar import NEW_YORK
from . import http

# In order of preference: companies tag the same line differently, and change tags over the years.
TAGS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "RevenuesNetOfInterestExpense"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "eps": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"],
}
FORMS = ("10-Q", "10-K")


def _period(start: str, end: str) -> str | None:
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days
    return "quarter" if 80 <= days <= 100 else "year" if 350 <= days <= 380 else None


def parse(ticker: str, facts: dict, filed_times: dict[str, datetime]) -> list[dict]:
    rows: dict[tuple, dict] = {}
    for metric, tags in TAGS.items():
        for rank, tag in enumerate(tags):
            for values in facts.get(tag, {}).get("units", {}).values():
                for v in values:
                    period = _period(v["start"], v["end"]) if v["form"] in FORMS and "start" in v else None
                    if not period:
                        continue
                    filing = f"sec-{v['accn']}"
                    # Without the exact time, assume the end of that day: late is safe, early would leak.
                    filed = filed_times.get(filing) or datetime.combine(date.fromisoformat(v["filed"]), time(23), NEW_YORK)
                    key, order = (metric, period, v["end"]), (filed.date(), rank)
                    if key not in rows or order < rows[key]["order"]:
                        rows[key] = dict(order=order, ticker=ticker, metric=metric, period=period,
                                         period_end=date.fromisoformat(v["end"]), value=float(v["val"]), filed_at=filed,
                                         filing_id=filing)
    # A period first seen over 200 days late is a comparison figure in a later report, not the original.
    return [{k: x for k, x in r.items() if k != "order"} for r in rows.values()
            if (r["filed_at"].date() - r["period_end"]).days <= 200]


def _company(ticker: str) -> list[dict]:
    times = {r["id"]: r["occurred_at"] for r in db.query(
        "SELECT id, occurred_at FROM events WHERE kind = 'filing' AND ticker = %s", (ticker,))}
    rows: dict[tuple, dict] = {}
    for number in universe.CIKS[ticker]:
        try:
            body = json.loads(http.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{number:010d}.json", max_age=86_400))
        except http.NotFound:   # registrants that stopped filing before 2009 have no data
            continue
        for r in parse(ticker, body["facts"].get("us-gaap", {}), times):
            rows.setdefault((r["metric"], r["period"], r["period_end"]), r)
    return list(rows.values())


def load() -> int:
    with ThreadPoolExecutor(6) as workers:
        batches = list(workers.map(_company, universe.CIKS))
    return sum(db.upsert("results", rows, ("ticker", "metric", "period", "period_end")) for rows in batches)
