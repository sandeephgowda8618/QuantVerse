"""Move Explainer: how much of a day's move was the market, the sector or the stock, and what came out around it?"""
import re
from collections import Counter
from datetime import date

import numpy as np
import pandas as pd
from pydantic import BaseModel

from .. import db
from ..market_calendar import close_of
from ..replay import NotAvailable, Replay
from .report import Evidence, Finding, Report, event_evidence

WINDOW = 120        # sessions used to learn how the stock normally follows the market
BIG = 2.0           # a move is big at this many normal days
FILING_WEIGHT = {"2.02": 1.0, "4.02": 1.0, "2.01": .8, "1.01": .7, "1.05": .7, "2.05": .7, "2.06": .7, "5.02": .6,
                 "8.01": .5, "7.01": .5}
MACRO_WEIGHT = {"fomc": .9, "cpi": .9, "jobs": .7}


class Parts(BaseModel):
    """Percentage points of the day's return. The three parts add up to the total."""
    total: float
    market: float
    sector: float
    own: float


class Cause(BaseModel):
    evidence_id: str
    title: str
    explains: str
    score: float
    why: str


class PricePoint(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: int


class BigMove(BaseModel):
    date: date
    change: float
    normal_days: float


class MovesReport(Report):
    big: bool
    normal_days: float
    parts: Parts
    causes: list[Cause]
    prices: list[PricePoint]


def split_return(returns: pd.DataFrame, ticker: str, sector: str | None) -> tuple[dict, float]:
    """Divide the last day's return using betas learned on the days before it.

    Returns the parts and how large the stock's own part is, in normal days.
    """
    today, past = returns.iloc[-1], returns.iloc[:-1].tail(WINDOW)
    total = float(today[ticker])
    factors = [] if ticker == "SPY" else ["SPY"]
    if sector and sector in returns and past[sector].notna().sum() >= 60 and pd.notna(today[sector]):
        factors.append(sector)
    if not factors:
        return dict(total=total, market=total, sector=0.0, own=0.0), 0.0
    data = past[[ticker, *factors]].dropna()
    # The sector column holds only what the sector did beyond the market.
    x_past = data[factors].copy()
    x_today = today[factors].copy()
    if len(factors) == 2:
        x_past[sector] -= x_past["SPY"]
        x_today[sector] -= x_today["SPY"]
    design = np.column_stack([np.ones(len(data)), x_past])
    beta, *_ = np.linalg.lstsq(design, data[ticker].to_numpy(), rcond=None)
    spread = float(np.std(data[ticker] - design @ beta, ddof=design.shape[1]))
    market = float(beta[1] * x_today["SPY"])
    sector_part = float(beta[2] * x_today[sector]) if len(factors) == 2 else 0.0
    own = total - market - sector_part
    return dict(total=total, market=market, sector=sector_part, own=own), own / spread if spread else 0.0


def topic_share(titles: list[str]) -> list[float]:
    """How much each headline is about the day's main story: the share of other headlines using its main words."""
    common = {"stock", "stocks", "shares", "market", "after", "with", "from", "this", "that", "what", "will", "inc", "here",
              "today", "news", "over", "corp", "company", "says", "amid", "into", "about", "more", "than", "price",
              "nyse", "nasdaq"}
    words = [{w for w in re.findall(r"[a-z]{4,}", t.lower())} - common for t in titles]
    counts = Counter(w for ws in words for w in ws)
    everywhere = {w for w, n in counts.items() if n > .8 * len(titles)}   # the company's own name
    if len(titles) < 3:
        return [0.0] * len(titles)
    shares = []
    for ws in words:
        best = sorted((counts[w] - 1 for w in ws - everywhere), reverse=True)[:2]
        shares.append(sum(best) / 2 / (len(titles) - 1))
    return shares


def rank_causes(events: list[dict], parts: dict, own_size: float) -> list[Cause]:
    """Score = how much this kind of news usually matters x the share of the move it could explain."""
    size = abs(parts["market"]) + abs(parts["sector"]) + abs(parts["own"]) or 1
    market_share, own_share = abs(parts["market"]) / size, abs(parts["own"]) / size
    stories = [e for e in events if e["kind"] == "news"]
    topic = dict(zip((e["id"] for e in stories), topic_share([e["title"] for e in stories]), strict=True))
    causes = []
    for e in events:
        if e["kind"] in MACRO_WEIGHT:
            weight, share, explains = MACRO_WEIGHT[e["kind"]], market_share, "market"
            if not e["payload"].get("scheduled", True):
                weight = 1.0
        elif e["kind"] == "filing":
            items = e["payload"].get("items", [])
            weight = max((FILING_WEIGHT.get(i, .2) for i in items), default=.3)
            # Earnings are a real cause even when the reaction was small; other filings are routine unless it moved.
            share, explains = own_share, "own"
            if abs(own_size) < 1.5 and "2.02" not in items:
                weight *= .4
        elif e["kind"] == "news":
            weight = (.45 if abs(own_size) >= 1.5 else .2) * (.7 + topic[e["id"]])
            share, explains = own_share, "own"
        else:
            continue
        local = e["occurred_at"]
        causes.append(Cause(evidence_id=e["id"], title=e["title"], explains=explains, score=round(weight * share, 3),
                            why=f"Published {local:%d %b %H:%M} UTC, between the previous close and this one."))
    return sorted((c for c in causes if c.score >= .05), key=lambda c: -c.score)


def analyse(replay: Replay, ticker: str) -> tuple[dict, float, float, list[dict]]:
    asset = db.query("SELECT kind, sector_etf FROM assets WHERE ticker = %s", (ticker,))[0]
    names = list(dict.fromkeys([ticker, "SPY", *filter(None, [asset["sector_etf"]])]))
    returns = replay.returns(names, WINDOW + 1)
    if len(returns) < 61 or returns.index[-1] != replay.day or returns[ticker].tail(61).isna().any():
        raise NotAvailable(f"{ticker} needs 60 earlier trading days of prices to judge {replay.day}.")
    parts, own_size = split_return(returns, ticker, asset["sector_etf"])
    normal = float(returns[ticker].iloc[:-1].std())
    events = replay.events(close_of(returns.index[-2]), ticker)
    return parts, own_size, parts["total"] / normal if normal else 0.0, events


def report(ticker: str, requested: date | None = None) -> MovesReport:
    replay = Replay.at(ticker, requested)
    parts, own_size, size, events = analyse(replay, ticker)
    causes = rank_causes(events, parts, own_size)
    pct = {k: round(v * 100, 2) for k, v in parts.items()}
    big = abs(size) >= BIG or abs(own_size) >= BIG
    lean = "up" if pct["total"] > 0 else "down" if pct["total"] < 0 else "neutral"
    price_source = Evidence(id=f"prices-{ticker}-{replay.day}", kind="prices", source="Yahoo Finance",
                            title=f"{ticker} daily prices to {replay.day}", at=replay.cutoff,
                            url=f"https://finance.yahoo.com/quote/{ticker}/history")
    findings = [Finding(id="moves.total", value=pct["total"], unit="%", lean=lean, evidence=[price_source.id],
                        text=f"{ticker} {'rose' if lean == 'up' else 'fell' if lean == 'down' else 'was flat at'} "
                             f"{abs(pct['total']):.2f}%, {abs(size):.1f} times a normal day.")]
    if ticker != "SPY":
        biggest = max(("market", "sector", "own"), key=lambda k: abs(pct[k]))
        label = {"market": "the whole market", "sector": "its sector", "own": f"{ticker} itself"}
        findings.append(Finding(
            id="moves.parts", value=pct[biggest], unit="points", evidence=[price_source.id],
            lean="up" if pct[biggest] > 0 else "down",
            text=f"Most of it came from {label[biggest]}: of the {pct['total']:+.2f}%, the market accounts for {pct['market']:+.2f} points, "
                 f"its sector for {pct['sector']:+.2f} and {ticker} itself for {pct['own']:+.2f}."))
    if causes:
        top = causes[0]
        findings.append(Finding(id="moves.cause", evidence=[top.evidence_id], value=top.score, unit="score",
                                text=f"Most likely linked to: {top.title}."))
        headline = f"{ticker} {pct['total']:+.2f}%. Most likely link: {top.title}."
    else:
        findings.append(Finding(id="moves.no_cause", evidence=[price_source.id],
                                text="Nothing in the loaded filings, releases or news lines up with this move."))
        headline = f"{ticker} {pct['total']:+.2f}%. No cause found in the loaded sources."
    used = {c.evidence_id for c in causes}
    prices = replay.prices(ticker, 90)
    return MovesReport(
        service="moves", ticker=ticker, requested=replay.requested, day=replay.day, known_until=replay.cutoff,
        headline=headline, findings=findings, big=big, normal_days=round(size, 2), parts=Parts(**pct), causes=causes[:8],
        evidence=[price_source, *(event_evidence(e) for e in events if e["id"] in used)],
        prices=[PricePoint(date=d, **r) for d, r in prices.drop(columns="adj_close").to_dict("index").items()],
        limits=["Timing shows what could have caused the move. It does not prove it did.",
                "Sector funds contain the stock itself, so for the largest companies part of its own move shows up as sector.",
                "Prices are daily, so moves inside the day are not separated.",
                "News is included only for days where it has been loaded."])


def recent(ticker: str, requested: date | None = None, days: int = 252, limit: int = 10) -> list[BigMove]:
    """The largest moves in the past year, measured against how the stock normally moved just before."""
    replay = Replay.at(ticker, requested)
    r = replay.returns([ticker], days + 60)[ticker]
    size = (r / r.shift(1).rolling(60).std()).tail(days).dropna()
    top = size[size.abs() >= BIG].abs().sort_values(ascending=False).head(limit).index
    return [BigMove(date=d, change=round(r[d] * 100, 2), normal_days=round(size[d], 1)) for d in top]
