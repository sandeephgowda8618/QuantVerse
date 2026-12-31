"""Macro Gap: how might the next session open, given the releases due before the bell?"""
from datetime import date

import numpy as np
import pandas as pd
from pydantic import BaseModel
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .. import db
from ..market_calendar import NEW_YORK, is_session, next_session
from ..replay import NotAvailable, Replay
from .report import Evidence, Finding, Report
from .risk import RELEASES, Upcoming, upcoming

MIN_HISTORY = 750
EVENTS = ("cpi", "jobs", "fomc")


class PastGap(BaseModel):
    date: date
    gap: float


class GapsReport(Report):
    next_session: date
    release: str | None
    chance_up: float
    usual_up: float
    chance_large: float
    usual_large: float
    large_means: float
    range_low: float
    range_high: float
    event_multiple: float | None
    past_events: list[PastGap]
    upcoming: list[Upcoming]


def release_flags(sessions: list[date], until: date) -> pd.DataFrame:
    """For each session: is CPI or jobs data due before its open, or was there a Fed decision the day before?"""
    flags = pd.DataFrame(0.0, index=pd.Index(sessions, name="date"), columns=list(EVENTS))
    for row in db.query("SELECT kind, release_at FROM calendar WHERE release_at < %s::date + 1", (until,)):
        day = row["release_at"].astimezone(NEW_YORK).date()
        affected = next_session(day) if row["kind"] == "fomc" or not is_session(day) else day
        if affected in flags.index:
            flags.loc[affected, row["kind"]] = 1.0
    return flags


def build(prices: pd.DataFrame, target_day: date, iv: pd.Series | None = None) -> pd.DataFrame:
    """One row per session, holding only facts known at the previous close. The last row is the day to predict."""
    p = prices.astype(float)
    adjust = p.adj_close / p.close     # removes dividend drops from the gap
    gap = p.open * adjust / (p.close * adjust).shift(1) - 1
    ret = p.adj_close.pct_change()
    size = gap.abs()
    index = [*p.index, target_day]
    known = pd.DataFrame(index=p.index)
    known["scale"] = size.ewm(halflife=10, min_periods=20).mean() * .5 + size.rolling(250, min_periods=120).mean() * .5
    known["large"] = size.rolling(252, min_periods=120).quantile(.8)
    known["usual_up"] = (gap > 0).astype(float).rolling(252, min_periods=120).mean()
    vol = ret.ewm(alpha=.06, min_periods=30).std()
    known["vol_now"] = np.log(vol / vol.rolling(252, min_periods=120).mean())
    known["gap_now"] = np.log(size.rolling(10).mean() / size.rolling(252, min_periods=120).mean())
    known["day_move"] = (ret / vol.shift(1)).clip(-5, 5)
    known["day_size"] = known["day_move"].abs()
    if iv is not None:
        known["iv_now"] = np.log(iv.astype(float).ffill(limit=5) / (vol * 252 ** .5))
    table = known.reindex(index).shift(1)
    table["gap"] = gap.reindex(index)
    table["nights"] = [np.nan, *((b - a).days for a, b in zip(index, index[1:], strict=False))]
    return table.join(release_flags(index, target_day))


SIZE_FEATURES = ["vol_now", "gap_now", "day_size", "iv_now", "nights", *EVENTS]
UP_FEATURES = ["vol_now", "day_move", "nights", *EVENTS]


def fit_predict(train: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    """Learn from finished sessions, then estimate the odds and range for others."""
    out = pd.DataFrame(index=rows.index)
    size = [c for c in SIZE_FEATURES if c in train and rows[c].notna().all()]
    train_size = train.dropna(subset=[*size, "large", "gap"])
    large = train_size.gap.abs() > train_size.large
    model = make_pipeline(StandardScaler(), LogisticRegression(alpha=2))
    out["chance_large"] = model.fit(train_size[size], large).predict_proba(rows[size])[:, 1]
    train_up = train.dropna(subset=[*UP_FEATURES, "gap"])
    model = make_pipeline(StandardScaler(), LogisticRegression(alpha=100))
    out["chance_up"] = model.fit(train_up[UP_FEATURES], train_up.gap > 0).predict_proba(rows[UP_FEATURES])[:, 1]
    ratio = (train.gap / train.scale).dropna()
    boost = pd.Series(1.0, rows.index)
    for kind in EVENTS:
        on = train.loc[ratio.index, kind] == 1
        if on.sum() >= 24:
            boost = boost.where(rows[kind] != 1, np.maximum(boost, ratio[on].abs().mean() / ratio[~on].abs().mean()))
    plain = ratio[(train.loc[ratio.index, list(EVENTS)] == 0).all(axis=1)]
    out["event_multiple"] = boost
    out["range_low"] = plain.quantile(.1) * rows.scale * boost
    out["range_high"] = plain.quantile(.9) * rows.scale * boost
    return out


def report(ticker: str, requested: date | None = None) -> GapsReport:
    replay = Replay.at(ticker, requested)
    prices = replay.prices(ticker)
    if len(prices) < MIN_HISTORY:
        raise NotAvailable(f"{ticker} needs three years of earlier prices to estimate the open after {replay.day}.")
    options = replay.options_daily(ticker)
    iv = options.iv_30.reindex(prices.index) if len(options) >= MIN_HISTORY and options.index[-1] == replay.day else None
    table = build(prices, replay.next_day, iv)
    row, train = table.iloc[[-1]], table.iloc[:-1]
    p = fit_predict(train, row).iloc[0]
    now = row.iloc[0]
    kinds = [k for k in EVENTS if now[k] == 1]
    kind = kinds[0] if kinds else None
    past = train[train[kind] == 1].gap.dropna().tail(24) if kind else pd.Series(dtype=float)
    price_source = Evidence(id=f"prices-{ticker}-{replay.day}", kind="prices", source="Yahoo Finance",
                            title=f"{ticker} daily prices to {replay.day}", at=replay.cutoff,
                            url=f"https://finance.yahoo.com/quote/{ticker}/history")
    calendar = Evidence(id=f"calendar-{replay.day}", kind="calendar", source="FRED and Federal Reserve",
                        title="US economic release calendar")
    both = [price_source.id, calendar.id]
    large_pct, chance_large, chance_up = now.large * 100, p.chance_large * 100, p.chance_up * 100
    findings = []
    if kind == "fomc":
        findings.append(Finding(id="gaps.release", evidence=[calendar.id],
                                text=f"The Federal Reserve decision came out on {replay.day:%d %b}, "
                                     f"before the {replay.next_day:%d %b} open."))
    elif kind:
        findings.append(Finding(id="gaps.release", evidence=[calendar.id],
                                text=f"{RELEASES[kind]} is due at 8:30 New York time on {replay.next_day:%d %b}, "
                                     "before the open."))
    else:
        findings.append(Finding(id="gaps.release", evidence=[calendar.id],
                                text=f"No inflation, jobs or Fed release falls before the {replay.next_day:%d %b} open."))
    findings.append(Finding(
        id="gaps.large", value=round(chance_large, 1), unit="%", evidence=both,
        text=f"Chance of a large opening gap (over {large_pct:.2f}% either way): {chance_large:.0f}%, against a usual 20%."))
    findings.append(Finding(
        id="gaps.range", value=round(p.range_high * 100, 2), unit="%", evidence=both,
        text=f"The open should land between {p.range_low * 100:+.2f}% and {p.range_high * 100:+.2f}% on 8 days out of 10."))
    direction = "no real lean" if abs(chance_up - now.usual_up * 100) < 3 else "a slight lean"
    findings.append(Finding(
        id="gaps.up", value=round(chance_up, 1), unit="%", evidence=both, lean="neutral",
        text=f"Chance of opening higher: {chance_up:.0f}%, against a usual {now.usual_up * 100:.0f}%. That is {direction}."))
    if kind and len(past):
        findings.append(Finding(
            id="gaps.past", value=round(float(past.abs().mean() * 100), 2), unit="%", evidence=both,
            text=f"After the last {len(past)} such releases the average gap was {past.abs().mean() * 100:.2f}% either way, "
                 f"and {int((past > 0).sum())} opened higher."))
    return GapsReport(
        service="gaps", ticker=ticker, requested=replay.requested, day=replay.day, known_until=replay.cutoff,
        headline=f"{ticker} has a {chance_large:.0f}% chance of a large gap at the {replay.next_day:%d %b} open.",
        findings=findings, evidence=[price_source, calendar], next_session=replay.next_day, release=kind,
        chance_up=round(chance_up, 1), usual_up=round(now.usual_up * 100, 1), chance_large=round(chance_large, 1),
        usual_large=20.0, large_means=round(large_pct, 2), range_low=round(p.range_low * 100, 2),
        range_high=round(p.range_high * 100, 2), event_multiple=round(p.event_multiple, 2) if kind else None,
        past_events=[PastGap(date=d, gap=round(g * 100, 2)) for d, g in past.items()], upcoming=upcoming(replay),
        limits=["Direction is close to a coin toss. The useful part is the size of the gap.",
                "Company earnings dates are not in the calendar, so single stocks can gap for reasons not seen here."])
