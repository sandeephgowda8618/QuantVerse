"""Reads tickers and dates out of a question with plain rules, so a model never has to get them right."""
import re
from datetime import date, timedelta

from .. import universe

MONTHS = "january february march april may june july august september october november december".split()
_MONTH = r"(?P<month>" + "|".join(rf"{m[:3]}(?:{m[3:]})?" for m in MONTHS) + r")\.?"
_DATES = [
    re.compile(r"(?P<year>\d{4})-(?P<m>\d\d)-(?P<day>\d\d)"),
    re.compile(rf"\b(?P<day>\d{{1,2}})(?:st|nd|rd|th)? (?:of )?{_MONTH},? (?P<year>\d{{4}})", re.I),
    re.compile(rf"\b{_MONTH} (?P<day>\d{{1,2}})(?:st|nd|rd|th)?,? (?P<year>\d{{4}})", re.I),
]
_WHOLE_MONTH = re.compile(rf"(?<!\d )\b{_MONTH},? (?P<year>\d{{4}})\b", re.I)
_QUARTER = re.compile(r"(quarter|three months|period)( that)? (ended|ending|to|through)( on)?\s*$", re.I)

ALIASES = {"google": "GOOGL", "facebook": "META", "s&p 500": "SPY", "s&p": "SPY", "the market": "SPY", "nasdaq": "QQQ",
           "small caps": "IWM", "russell 2000": "IWM", "exxon": "XOM", "ge": "GE", "bank of america": "BAC",
           "eli lilly": "LLY", "lilly": "LLY", "home depot": "HD", "jpmorgan": "JPM", "goldman": "GS", "coke": "KO"}


def _names() -> dict[str, str]:
    names = {}
    for ticker, (name, _) in universe.STOCKS.items():
        names[name.lower()] = ticker
        first = re.split(r"[ &'-]", name.lower())[0]
        if first not in ("home", "bank", "eli", "general"):
            names[first] = ticker
    return names | ALIASES


def tickers(question: str) -> list[str]:
    """Covered tickers in the order they appear."""
    known, spots = {a["ticker"] for a in universe.assets()}, {}
    for m in re.finditer(r"\b[A-Z]{2,5}\b", question):
        if m[0] in known:
            spots.setdefault(m[0], m.start())
    for name, ticker in _names().items():
        for m in re.finditer(rf"(?<!\w){re.escape(name)}(?!\w)", question, re.I):
            if name == "ge" and m[0] != "GE":
                continue
            spots[ticker] = min(spots.get(ticker, 10**6), m.start())
    return sorted(spots, key=spots.get)


def dates(question: str) -> tuple[list[date], list[date]]:
    """Days mentioned, and separately the ends of reporting quarters."""
    days: dict[int, date] = {}
    quarters: dict[int, date] = {}
    rest = question
    for pattern in _DATES:
        for m in pattern.finditer(rest):
            month = int(m["m"]) if "m" in m.groupdict() else [x[:3] for x in MONTHS].index(m["month"][:3].lower()) + 1
            try:
                found = date(int(m["year"]), month, int(m["day"]))
            except ValueError:
                continue
            (quarters if _QUARTER.search(question[:m.start()]) else days)[m.start()] = found
        rest = pattern.sub(lambda m: " " * len(m[0]), rest)
    return [days[k] for k in sorted(days)], [quarters[k] for k in sorted(quarters)]


def spans(question: str) -> list[tuple[date | None, date]]:
    """What the question covers: single days as (None, day), periods as (first, last)."""
    days, _ = dates(question)
    if len(days) == 2 and re.search(r"\b(from|between)\b.*\b(to|and|until|through)\b", question, re.I):
        return [(min(days), max(days))]
    if len(days) == 1 and re.search(r"\b(since|after)\b(?! hours)", question, re.I):
        return [(days[0], date.max)]
    return [(None, d) for d in days] + months(question) or years(question)


def years(question: str) -> list[tuple[date, date]]:
    return [(date(int(y), 1, 1), date(int(y), 12, 31)) for y in re.findall(r"\b(?:in|of|during|for) ((?:19|20)\d\d)\b", question)]


def months(question: str) -> list[tuple[date, date]]:
    """Whole months mentioned without a day, as first and last dates."""
    rest = question
    for pattern in _DATES:
        rest = pattern.sub(lambda m: " " * len(m[0]), rest)
    out = []
    for m in _WHOLE_MONTH.finditer(rest):
        first = date(int(m["year"]), [x[:3] for x in MONTHS].index(m["month"][:3].lower()) + 1, 1)
        out.append((first, (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)))
    return out
