"""Day: all four services for one ticker and date."""
from datetime import date
from typing import Literal

from pydantic import BaseModel

from ..replay import NotAvailable, Replay
from . import gaps, moves, options, risk

SERVICES = {"options": options.report, "moves": moves.report, "gaps": gaps.report, "risk": risk.report}


class Missing(BaseModel):
    """A service that could not answer, and why."""
    status: Literal["not_available"] = "not_available"
    reason: str
    nearest_date: date | None = None


class DayReport(BaseModel):
    ticker: str
    requested: date
    day: date
    options: options.OptionsReport | Missing
    moves: moves.MovesReport | Missing
    gaps: gaps.GapsReport | Missing
    risk: risk.RiskReport | Missing


def attempt(service: str, ticker: str, requested: date | None):
    try:
        return SERVICES[service](ticker, requested)
    except NotAvailable as e:
        return Missing(reason=e.reason, nearest_date=e.nearest_date)


def report(ticker: str, requested: date | None = None) -> DayReport:
    replay = Replay.at(ticker, requested)
    return DayReport(ticker=ticker, requested=replay.requested, day=replay.day,
                     **{name: attempt(name, ticker, requested) for name in SERVICES})
