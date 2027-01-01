"""Company filings from SEC EDGAR, stamped with the second they were accepted."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html import unescape

from psycopg.types.json import Jsonb

from .. import db, universe
from ..config import settings
from . import http

ITEMS = {
    "1.01": "signed a major agreement", "1.02": "ended a major agreement", "1.05": "cybersecurity incident",
    "2.01": "completed an acquisition or sale", "2.02": "quarterly results", "2.03": "took on new debt",
    "2.05": "restructuring or layoffs", "2.06": "asset write-down", "3.02": "sold unregistered shares",
    "4.02": "past accounts can't be relied on", "5.02": "director or executive change",
    "5.03": "changed its bylaws", "5.07": "shareholder vote results", "7.01": "investor update",
    "8.01": "other event",
}
FORMS = {"8-K": "8-K", "10-Q": "quarterly report", "10-K": "annual report"}


def _rows(ticker: str, cik: str, block: dict) -> list[dict]:
    rows = []
    for form, accepted, items, accession, doc in zip(
            block["form"], block["acceptanceDateTime"], block["items"], block["accessionNumber"],
            block["primaryDocument"], strict=True):
        if form not in FORMS or accepted < "2007":
            continue
        codes = [c for c in items.split(",") if c in ITEMS]
        what = "; ".join(ITEMS[c] for c in codes) or FORMS[form]
        folder = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}"
        rows.append(dict(
            id=f"sec-{accession}", kind="filing", ticker=ticker,
            occurred_at=datetime.fromisoformat(accepted.replace("Z", "+00:00")),
            title=f"{universe.STOCKS[ticker][0]} filed {'an' if form == '8-K' else 'its'} {FORMS[form]}"
                  + (f": {what}" if form == "8-K" and codes else ""),
            detail="", source="SEC EDGAR", url=f"{folder}/{doc}" if doc else folder,
            payload=Jsonb(dict(form=form, items=codes))))
    return rows


def _company(ticker: str) -> list[dict]:
    base = "https://data.sec.gov/submissions/"
    rows = []
    for position, number in enumerate(universe.CIKS[ticker]):
        cik = f"{number:010d}"
        data = json.loads(http.get(f"{base}CIK{cik}.json", max_age=86_400))
        if position == 0 and data["tickers"] and ticker not in data["tickers"]:
            raise RuntimeError(f"SEC company {cik} is {data['name']}, not {ticker}")
        rows += _rows(ticker, cik, data["filings"]["recent"])
        for older in data["filings"]["files"]:
            if older["filingTo"] >= "2007":
                rows += _rows(ticker, cik, json.loads(http.get(base + older["name"], max_age=30 * 86_400)))
    return rows


def load() -> int:
    with ThreadPoolExecutor(6) as workers:
        batches = list(workers.map(_company, universe.CIKS))
    for ticker, numbers in universe.CIKS.items():
        db.execute("UPDATE assets SET cik = %s WHERE ticker = %s", (f"{numbers[0]:010d}", ticker))
    return sum(db.upsert("events", rows, ("id",), update=False) for rows in batches)


def excerpt(event: dict, limit: int = 3000) -> str:
    """The readable start of a filing. For results, that is the attached press release.

    www.sec.gov serves documents only to clients that give a contact, so this needs SEC_CONTACT.
    """
    if not settings.sec_contact:
        raise RuntimeError("Reading filing text needs SEC_CONTACT (an email the SEC can reach) in .env")
    agent = {"User-Agent": f"Market research client {settings.sec_contact}"}
    folder = event["url"].rsplit("/", 1)[0]
    url = event["url"]
    if "2.02" in event["payload"].get("items", []):
        names = [f["name"] for f in json.loads(http.get(f"{folder}/index.json", headers=agent))["directory"]["item"]]
        release = [n for n in names if re.search(r"ex[-_]?\d*99|99[-_.]?0?1|pr\.htm", n, re.I) and n.endswith((".htm", ".html"))]
        url = f"{folder}/{release[0]}" if release else url
    page = re.sub(r"(?is)<(script|style|ix:header).*?</\1>", " ", http.get(url, headers=agent))
    text = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", page))).strip()
    return text[:limit]
