"""Risk: how risky is this ticker now compared with its own past, and what is driving it?"""
from datetime import date, datetime

import numpy as np
import pandas as pd
from pydantic import BaseModel

from .. import db, universe
from ..market_calendar import close_of, next_session
from ..replay import NotAvailable, Replay
from . import volatility
from .report import Evidence, Finding, Report, ordinal

DECAY = 0.94        # weight kept from one day to the next when estimating volatility
SAMPLE = 750        # past days used for loss limits
HISTORY = 756       # past days each measure is ranked against
RELEASES = {"cpi": "US inflation", "jobs": "US jobs report", "fomc": "Federal Reserve decision"}


class Driver(BaseModel):
    name: str
    label: str
    value: float
    unit: str
    percentile: float


class Upcoming(BaseModel):
    kind: str
    title: str
    at: datetime


class RiskPoint(BaseModel):
    date: date
    volatility: float
    drawdown: float


class MonthAhead(BaseModel):
    volatility: float      # yearly rate, %
    move: float            # one-sigma move over the next 20 sessions, %
    basis: str


class RiskReport(Report):
    score: float
    level: str
    loss_limit_95: float
    loss_limit_99: float
    average_bad_loss: float
    beta: float | None
    month_ahead: MonthAhead | None
    drivers: list[Driver]
    upcoming: list[Upcoming]
    history: list[RiskPoint]


def forecast_volatility(returns: pd.Series) -> pd.Series:
    """Volatility expected for the NEXT day, using returns up to and including each day."""
    return (returns ** 2).ewm(alpha=1 - DECAY, min_periods=60).mean() ** .5


def loss_limits(returns: pd.Series, sigma: pd.Series, levels=(.05, .01)) -> pd.DataFrame:
    """Next-day loss limits: past surprises, rescaled to the volatility expected now."""
    surprise = returns / sigma.shift(1)
    return pd.DataFrame({q: surprise.rolling(SAMPLE, min_periods=250).quantile(q) * sigma for q in levels})


def upcoming(replay: Replay, sessions: int = 5) -> list[Upcoming]:
    end = replay.day
    for _ in range(sessions):
        end = next_session(end)
    rows = db.query("SELECT kind, release_at AS at FROM calendar WHERE release_at > %s AND release_at <= %s ORDER BY 2",
                    (replay.cutoff, close_of(end)))
    return [Upcoming(title=RELEASES[r["kind"]], **r) for r in rows]


def report(ticker: str, requested: date | None = None) -> RiskReport:
    replay = Replay.at(ticker, requested)
    prices = replay.prices(ticker, HISTORY + SAMPLE + 60)
    r = prices.adj_close.pct_change().dropna()
    if len(r) < 320:
        raise NotAvailable(f"{ticker} needs about 15 months of earlier prices to judge risk on {replay.day}.")
    sigma = forecast_volatility(r)
    limits = loss_limits(r, sigma).iloc[-1]
    surprise = (r / sigma.shift(1)).tail(SAMPLE).dropna()
    worst = surprise[surprise <= surprise.quantile(.05)].mean() * sigma.iloc[-1]
    drawdown = prices.adj_close / prices.adj_close.rolling(252, min_periods=60).max() - 1
    traded = prices.close * prices.volume
    impact = (r.abs() / traded.where(traded > 0)).rolling(20).mean()
    downside = (r.clip(upper=0) ** 2).rolling(60).mean() ** .5
    measures = {
        "volatility": ("Volatility expected tomorrow, yearly rate", sigma * 252 ** .5 * 100, "%"),
        "downside": ("Size of down days, last 60 sessions, yearly rate", downside * 252 ** .5 * 100, "%"),
        "drawdown": ("Fall from the 12-month high", -drawdown * 100, "%"),
        "liquidity": ("Price move per $1bn traded", impact * 1e9 * 100, "%"),
    }
    options = replay.options_daily(ticker, HISTORY)
    if len(options) >= 120 and options.index[-1] == replay.day and pd.notna(options.iv_30.iloc[-1]):
        measures["implied"] = ("Volatility priced into options", options.iv_30.astype(float) * 100, "%")
    drivers = []
    for name, (label, series, unit) in measures.items():
        series = series.dropna()
        past = series.iloc[-HISTORY - 1:-1]
        drivers.append(Driver(name=name, label=label, unit=unit, value=round(float(series.iloc[-1]), 3),
                              percentile=round(float((past < series.iloc[-1]).mean() * 100), 1)))
    score = float(np.mean([d.percentile for d in drivers]))
    level = "high" if score >= 85 else "raised" if score >= 65 else "normal" if score >= 35 else "low"
    beta = None
    if ticker != "SPY":
        pair = replay.returns([ticker, "SPY"], 120).dropna()
        beta = round(float(pair[ticker].cov(pair["SPY"]) / pair["SPY"].var()), 2)
    source = Evidence(id=f"prices-{ticker}-{replay.day}", kind="prices", source="Yahoo Finance", at=replay.cutoff,
                      title=f"{ticker} daily prices to {replay.day}",
                      url=f"https://finance.yahoo.com/quote/{ticker}/history")
    evidence = [source]
    top = max(drivers, key=lambda d: d.percentile)
    findings = [
        Finding(id="risk.score", value=round(score, 1), unit="of 100", evidence=[source.id],
                lean="down" if score >= 65 else "neutral",
                text=f"Risk is {level}: {score:.0f} out of 100 against {ticker}'s own past three years."),
        Finding(id="risk.loss_limit", value=round(-limits[.05] * 100, 2), unit="%", evidence=[source.id],
                text=f"On 19 days out of 20, the next day's loss should be smaller than {-limits[.05] * 100:.1f}%. "
                     f"When it is worse, the average loss is {-worst * 100:.1f}%."),
        Finding(id="risk.driver", value=top.value, unit=top.unit, evidence=[source.id],
                text=f"What adds most to the risk score: {top.label.lower()}, at {top.value:.1f}{top.unit} "
                     f"({ordinal(top.percentile)} percentile)."),
    ]
    if beta is not None:
        findings.append(Finding(id="risk.beta", value=beta, unit="x", evidence=[source.id],
                                text=f"{ticker} has recently moved {beta:.2f}% for each 1% move in the S&P 500."))
    priced = ticker in universe.OPTION_TICKERS and len(options) and options.index[-1] == replay.day
    implied = float(options.iv_30.iloc[-1]) if priced and pd.notna(options.iv_30.iloc[-1]) else None
    month, outlook = None, volatility.forecast(replay.prices(ticker), implied)
    if outlook:
        month = MonthAhead(volatility=round(outlook[0] * 100, 1), move=round(outlook[0] * (volatility.AHEAD / 252) ** .5 * 100, 1), basis=outlook[1])
        findings.append(Finding(id="risk.month", value=month.volatility, unit="%", evidence=[source.id],
                                text=f"Over the next 20 sessions, {month.basis} point to volatility of about {month.volatility:.1f}% a year, "
                                     f"or a move of roughly {month.move:.1f}% either way."))
    ahead = upcoming(replay)
    if ahead:
        evidence.append(Evidence(id=f"calendar-{replay.day}", kind="calendar", source="FRED and Federal Reserve",
                                 title="US economic release calendar"))
        names = ", ".join(f"{e.title} on {e.at:%d %b}" for e in ahead)
        findings.append(Finding(id="risk.upcoming", evidence=[evidence[-1].id], value=len(ahead), unit="releases",
                                text=f"Due in the next five sessions: {names}."))
    history = pd.DataFrame({"volatility": sigma * 252 ** .5 * 100, "drawdown": drawdown * 100}).dropna().tail(252)
    return RiskReport(
        service="risk", ticker=ticker, requested=replay.requested, day=replay.day, known_until=replay.cutoff,
        headline=f"{ticker} risk is {level} ({score:.0f} out of 100).", findings=findings, evidence=evidence,
        score=round(score, 1), level=level, loss_limit_95=round(-limits[.05] * 100, 2),
        loss_limit_99=round(-limits[.01] * 100, 2), average_bad_loss=round(-worst * 100, 2), beta=beta, month_ahead=month, drivers=drivers,
        upcoming=ahead, history=[RiskPoint(date=d, volatility=round(v.volatility, 2), drawdown=round(v.drawdown, 2))
                                 for d, v in history.iterrows()],
        limits=["The score compares the ticker with its own past, not with other tickers.",
                "Loss limits describe usual conditions. A shock unlike the past can exceed them."])
