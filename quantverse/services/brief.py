"""The morning brief: of every covered ticker, which few deserve a look, and why?"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from psycopg.types.json import Jsonb
from pydantic import BaseModel

from .. import db, universe
from ..replay import NotAvailable, Replay
from . import moves, options, risk
from .report import Evidence, Finding
from .risk import Upcoming, upcoming


class Pick(BaseModel):
    ticker: str
    name: str
    score: float
    reasons: list[Finding]


class Brief(BaseModel):
    day: date
    headline: str
    scanned: int
    picks: list[Pick]
    skipped: dict[str, str]
    upcoming: list[Upcoming]
    evidence: list[Evidence]


def look(ticker: str, day: date) -> tuple[Pick, list[Evidence]] | str:
    """Score how far one ticker's day was from its own normal. Returns the reason if it can't be judged."""
    try:
        moved, risky = moves.report(ticker, day), risk.report(ticker, day)
    except NotAvailable as e:
        return e.reason
    if moved.day != day:
        return f"No prices for {day}."
    found = {f.id: f for r in (moved, risky) for f in r.findings}
    evidence = [*moved.evidence, *risky.evidence]
    # On a day when everything falls together, only SPY speaks for the market. Others count for what they did themselves.
    parts = moved.parts
    size = abs(moved.normal_days) * (1 if ticker == "SPY" or not parts.total else min(abs(parts.own / parts.total), 1))
    score, reasons = 0.0, []
    if size >= moves.BIG:
        score += size
        reasons += [f for f in moved.findings if f.id != "moves.other"][:3]
    if risky.score >= 85:
        score += (risky.score - 80) / 10
        reasons += [found["risk.score"], found["risk.driver"]]
    if ticker in universe.OPTION_TICKERS:
        try:
            flow = options.report(ticker, day)
            high = [f for f in flow.findings for m in flow.metrics
                    if f.id == f"options.{m.name}" and m.percentile is not None and m.percentile >= options.UNUSUAL]
            score, reasons, evidence = score + len(high), reasons + high, evidence + flow.evidence
        except NotAvailable:
            pass
    names = {a["ticker"]: a["name"] for a in universe.assets()}
    return Pick(ticker=ticker, name=names[ticker], score=round(score, 2), reasons=reasons), evidence


def build(requested: date | None = None, limit: int = 6) -> Brief:
    replay = Replay.at("SPY", requested)
    tickers = [a["ticker"] for a in universe.assets()]
    with ThreadPoolExecutor(6) as workers:
        looked = dict(zip(tickers, workers.map(lambda t: look(t, replay.day), tickers), strict=True))
    good = [v for v in looked.values() if not isinstance(v, str)]
    ranked = sorted((g for g in good if g[0].reasons), key=lambda g: -g[0].score)
    top = ranked[:limit]
    used = {e for pick, _ in top for f in pick.reasons for e in f.evidence}
    evidence = {e.id: e for _, items in top for e in items if e.id in used}
    names = ", ".join(p.ticker for p, _ in top[:3])
    headline = (f"{len(ranked)} of {len(good)} tickers stood out. Start with {names}." if top else
                f"A quiet day: none of the {len(good)} tickers moved or carried risk far from its own normal.")
    return Brief(day=replay.day, headline=headline, scanned=len(good), picks=[p for p, _ in top],
                 skipped={t: v for t, v in looked.items() if isinstance(v, str)}, upcoming=upcoming(replay),
                 evidence=list(evidence.values()))


def report(requested: date | None = None) -> Brief:
    """The stored brief for a day, built on first use."""
    day = Replay.at("SPY", requested).day
    if saved := db.query("SELECT result FROM briefs WHERE day = %s", (day,)):
        return Brief(**saved[0]["result"])
    return save(day)


def save(day: date | None = None) -> Brief:
    brief = build(day)
    db.upsert("briefs", [dict(day=brief.day, result=Jsonb(brief.model_dump(mode="json")))], ("day",))
    return brief
