"""The answer format shared by every service."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    id: str
    kind: str
    title: str
    source: str
    at: datetime | None = None
    url: str | None = None


class Finding(BaseModel):
    """One statement, the number behind it, and the evidence it rests on."""
    id: str
    text: str
    value: float | None = None
    unit: str | None = None
    lean: Literal["up", "down", "neutral"] | None = None
    evidence: list[str] = Field(default_factory=list)


class Report(BaseModel):
    service: str
    ticker: str
    requested: date
    day: date = Field(description="The trading day answered for: the last session on or before the requested date")
    known_until: datetime = Field(description="Nothing published after this moment was used")
    headline: str
    findings: list[Finding]
    evidence: list[Evidence]
    limits: list[str] = Field(default_factory=list, description="What this answer cannot tell you")


def event_evidence(event: dict) -> Evidence:
    return Evidence(id=event["id"], kind=event["kind"], title=event["title"], source=event["source"],
                    at=event["occurred_at"], url=event["url"])


def percentile(history, value: float) -> float:
    """Share of past values below this one, 0 to 100."""
    past = history.dropna()
    return float((past < value).mean() * 100) if len(past) else float("nan")


def ordinal(n: float) -> str:
    n = round(n)
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"
