"""Options Flow: is today's options activity unusual, and which way does it lean?"""
from datetime import date

import duckdb
import numpy as np
import pandas as pd
from pydantic import BaseModel

from .. import universe
from ..config import settings
from ..ingest.options import chain_files
from ..replay import NotAvailable, Replay
from .report import Evidence, Finding, Report, ordinal

YEAR = 252
ENOUGH = 81  # the day itself and the 80 before it
HOLE = 15    # a longer break, in days, starts the history again
UNUSUAL = 95  # a day is unusual when its volume beats this share of the past year
METRICS = {
    "activity": ("Options volume against its 20-day average", "x"),
    "put_call": ("Put volume divided by call volume", "ratio"),
    "iv_30": ("30-day implied volatility", "%"),
    "skew_30": ("Extra implied volatility on downside puts", "points"),
    "opening_share": ("Volume in contracts trading above their open interest", "%"),
}


class Metric(BaseModel):
    name: str
    label: str
    unit: str
    value: float | None
    percentile: float | None
    usual_low: float | None
    usual_high: float | None


class Contract(BaseModel):
    contract_id: str
    type: str
    strike: float
    expiration: date
    days_left: int
    volume: int
    open_interest: int
    times_normal: float
    price: float
    premium: float
    implied_volatility: float | None
    delta: float


class HistoryPoint(BaseModel):
    date: date
    call_volume: int
    put_volume: int
    iv_30: float | None
    skew_30: float | None
    put_call: float | None


class OptionsReport(Report):
    unusual: bool        # about volume only; see metrics for the rest
    metrics: list[Metric]
    contracts: list[Contract]
    history: list[HistoryPoint]


def features(daily: pd.DataFrame) -> pd.DataFrame:
    """Daily metrics, using only that day and earlier ones."""
    out = pd.DataFrame(index=daily.index)
    volume = (daily.call_volume + daily.put_volume).astype(float)
    out["activity"] = volume / volume.shift(1).rolling(20).mean()
    out["put_call"] = daily.put_volume / daily.call_volume.where(daily.call_volume > 0)
    out["iv_30"] = daily.iv_30.astype(float)
    out["skew_30"] = daily.skew_30.astype(float)
    out["opening_share"] = daily.opening_share
    return out


def trailing_percentile(series: pd.Series, window: int = YEAR) -> pd.Series:
    """Each value's percentile among the `window` values before it."""
    values = series.to_numpy(float)
    out = np.full(len(values), np.nan)
    for i in range(60, len(values)):
        past = values[max(0, i - window):i]
        past = past[~np.isnan(past)]
        if len(past) >= 60 and not np.isnan(values[i]):
            out[i] = (past < values[i]).mean() * 100
    return pd.Series(out, series.index)


def unusual_contracts(ticker: str, day: date, limit: int = 15) -> list[Contract]:
    """Contracts trading far above what similar contracts traded over the previous 20 sessions.

    "Similar" means the same type, a similar time to expiry and a similar delta.
    """
    files = chain_files(ticker, range(day.year - 1, day.year + 1))
    if not files:
        raise NotAvailable(f"The option chains for {ticker} in {day.year} are not on this machine.")
    rows = duckdb.connect().execute("""
        WITH o AS (
            SELECT *, date_diff('day', date::DATE, expiration::DATE) AS days_left,
                   type || '/' || CASE WHEN days_left = 0 THEN '0' WHEN days_left <= 7 THEN '7' WHEN days_left <= 30
                       THEN '30' WHEN days_left <= 90 THEN '90' ELSE 'long' END
                   || '/' || least(floor(abs(delta) * 5), 4)::INT AS peers
            FROM read_parquet($files, union_by_name=true) WHERE date <= $day AND date >= $since
        ), sessions AS (SELECT DISTINCT date FROM o WHERE date < $day ORDER BY date DESC LIMIT 20),
        normal AS (SELECT peers, avg(volume) AS usual FROM o WHERE date IN (SELECT date FROM sessions) GROUP BY peers)
        SELECT contract_id, type, strike, expiration::DATE AS expiration, days_left, volume, open_interest,
               round(volume / greatest(usual, 10), 1) AS times_normal, mark AS price, volume * mark * 100 AS premium,
               CASE WHEN implied_volatility BETWEEN 0.02 AND 4 THEN implied_volatility END AS implied_volatility, delta
        FROM o JOIN normal USING (peers)
        WHERE date = $day AND volume >= 500 AND volume > open_interest AND volume >= 5 * greatest(usual, 10)
        ORDER BY premium * ln(times_normal) DESC LIMIT $limit""",
        {"files": files, "day": str(day), "since": str(day - pd.Timedelta(days=45)), "limit": limit})
    names = [c[0] for c in rows.description]
    return [Contract(**dict(zip(names, r, strict=True))) for r in rows.fetchall()]


def _number(x: float) -> float | None:
    return None if pd.isna(x) else round(float(x), 4)


def unbroken(daily: pd.DataFrame) -> pd.DataFrame:
    """The latest run of days without a long hole, so "unusual" never compares across missing months."""
    days = pd.Series(pd.to_datetime(daily.index), daily.index)
    holes = days.diff() > pd.Timedelta(days=HOLE)
    return daily[holes.cumsum() == holes.sum()] if len(daily) else daily


def report(ticker: str, requested: date | None = None) -> OptionsReport:
    replay = Replay.at(ticker, requested)
    daily = unbroken(replay.options_daily(ticker, YEAR * 2))
    if daily.empty and ticker not in universe.OPTION_TICKERS:
        raise NotAvailable(f"There is no {ticker} options history yet. Past chains cover {', '.join(universe.OPTION_TICKERS)}; "
                           "the daily worker adds other tickers from the day it first runs.")
    if daily.empty or daily.index[-1] != replay.day:
        last = daily.index[-1] if len(daily) else None
        raise NotAvailable(f"There is no {ticker} option chain for {replay.day}.", last)
    table = features(daily)
    today, past = table.iloc[-1], table.iloc[-YEAR - 1:-1]
    metrics = []
    for name, (label, unit) in METRICS.items():
        scale = 100 if unit in ("%", "points") else 1
        history = past[name].dropna()
        ok = not pd.isna(today[name]) and len(history) >= 60
        metrics.append(Metric(
            name=name, label=label, unit=unit, value=_number(today[name] * scale),
            percentile=_number((history < today[name]).mean() * 100) if ok else None,
            usual_low=_number(history.quantile(.1) * scale) if ok else None,
            usual_high=_number(history.quantile(.9) * scale) if ok else None))
    by = {m.name: m for m in metrics}
    contracts = unusual_contracts(ticker, replay.day)
    live = (settings.options_dir / ticker.lower() / f"options_{replay.day.year}_{replay.day:%m-%d}.parquet").exists()
    source = Evidence(id=f"chain-{ticker}-{replay.day}", kind="option_chain", source="Yahoo Finance" if live else "options-dataset-hist",
                      title=f"{ticker} option chain at the close, {replay.day}", at=replay.cutoff,
                      url=f"https://finance.yahoo.com/quote/{ticker}/options" if live else
                      "https://github.com/anahatsingh-ui/options-dataset-hist")
    findings = []

    def add(name: str, text: str, lean: str = "neutral") -> None:
        findings.append(Finding(id=f"options.{name}", text=text, value=by[name].value, unit=by[name].unit, lean=lean,
                                evidence=[source.id]))

    if (m := by["activity"]).percentile is not None:
        add("activity", f"Options volume was {m.value:.1f} times its 20-day average, busier than "
                        f"{m.percentile:.0f}% of days in the past year.")
    if (m := by["put_call"]).percentile is not None:
        word, lean = (("heavier in puts than usual", "down") if m.percentile >= 80 else
                      ("heavier in calls than usual", "up") if m.percentile <= 20 else ("a normal mix", "neutral"))
        add("put_call", f"{m.value:.2f} puts traded for every call, {word} ({ordinal(m.percentile)} percentile).", lean)
    if (m := by["iv_30"]).percentile is not None:
        move = m.value * (30 / 365) ** .5
        add("iv_30", f"30-day implied volatility was {m.value:.1f}% ({ordinal(m.percentile)} percentile), "
                     f"which prices in a move of about {move:.1f}% either way over a month.")
    if (m := by["skew_30"]).percentile is not None:
        add("skew_30", f"Downside puts cost {m.value:.1f} volatility points more than upside calls "
                       f"({ordinal(m.percentile)} percentile).",
            "down" if m.percentile >= 80 else "up" if m.percentile <= 20 else "neutral")
    if len(table) < 81:                                # too short to rank, so just state the day's values
        if by["iv_30"].value is not None:
            add("iv_30", f"30-day implied volatility was {by['iv_30'].value:.1f}%, which prices in a move of about "
                         f"{by['iv_30'].value * (30 / 365) ** .5:.1f}% either way over a month.")
        if by["put_call"].value is not None:
            add("put_call", f"{by['put_call'].value:.2f} puts traded for every call.")
    if contracts:
        c = contracts[0]
        findings.append(Finding(
            id="options.top_contract", value=c.times_normal, unit="x", evidence=[source.id], lean="neutral",
            text=f"The standout contract was the {c.expiration:%d %b %Y} ${c.strike:g} {c.type}: {c.volume:,} traded "
                 f"against {c.open_interest:,} already open, {c.times_normal:g} times the volume of similar contracts."))
    unusual = (by["activity"].percentile or 0) >= UNUSUAL
    leans = [f.lean for f in findings if f.lean in ("up", "down")]
    lean = ("leaning defensive" if leans.count("down") > leans.count("up") else
            "leaning optimistic" if leans.count("up") > leans.count("down") else "with no clear lean")
    names = {"put_call": "put demand", "iv_30": "implied volatility", "skew_30": "the price of downside puts"}
    high = [n for k, n in names.items() if (by[k].percentile or 0) >= UNUSUAL]
    volume = "unusually high" if unusual else "normal"
    extremes = f" Near a one-year high: {', '.join(high)}." if high else ""
    history = table.join(daily[["call_volume", "put_volume"]]).tail(YEAR)
    return OptionsReport(
        service="options", ticker=ticker, requested=replay.requested, day=replay.day, known_until=replay.cutoff,
        headline=(f"{ticker} options volume was {volume}, {lean}.{extremes}" if len(table) >= ENOUGH else
                  f"{ticker} has {len(table)} of the 80 days of options history needed to say what is unusual."),
        findings=findings, evidence=[source], unusual=unusual, metrics=metrics, contracts=contracts,
        history=[HistoryPoint(date=d, call_volume=r.call_volume, put_volume=r.put_volume, iv_30=_number(r.iv_30),
                              skew_30=_number(r.skew_30), put_call=_number(r.put_call)) for d, r in history.iterrows()],
        limits=["Unusual volume has not predicted bigger moves: see /v1/evaluations. Read it as a description of the day.",
                "End-of-day data does not say who bought and who sold, so the lean is a hint, not a fact.",
                "Open interest is counted overnight, so new positions are inferred, not observed."])
