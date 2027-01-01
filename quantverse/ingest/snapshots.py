"""Today's option chains from Yahoo, saved in the same layout as the historical files.

Yahoo only serves the current chain, so a missed day can't be collected later.
"""
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf
from scipy.stats import norm

from .. import db, universe
from ..config import settings
from ..market_calendar import NEW_YORK, close_of, is_session, next_session, open_of
from .options import summarise

log = logging.getLogger(__name__)
SETTLED = timedelta(minutes=20)     # Yahoo's quotes run 15 minutes behind


class TooLate(Exception):
    """The chain on offer no longer belongs to the day wanted."""


def finished_session(now: datetime | None = None) -> date:
    """The latest session whose close is final."""
    now = now or datetime.now(UTC)
    day = now.astimezone(NEW_YORK).date()
    while not is_session(day) or now < close_of(day) + SETTLED:
        day -= timedelta(days=1)
    return day


def in_layout(ticker: str, day: date, expiration: date, spot: float, calls: pd.DataFrame, puts: pd.DataFrame) -> pd.DataFrame:
    sides = [df.assign(type=kind) for kind, df in (("call", calls), ("put", puts)) if len(df)]
    if not sides:
        return pd.DataFrame()
    c = pd.concat(sides, ignore_index=True)
    # Volume stays on Yahoo's page until a contract trades again, so older trades must not count as today's.
    traded = pd.to_datetime(c.lastTradeDate, utc=True).dt.tz_convert(NEW_YORK).dt.date == day
    years = max((expiration - day).days, .5) / 365
    iv = c.impliedVolatility.astype(float).where(lambda x: x.between(.02, 4))
    d1 = (np.log(spot / c.strike) + iv ** 2 / 2 * years) / (iv * years ** .5)
    quoted = (c.bid.fillna(0) > 0) & (c.ask.fillna(0) > 0)
    return pd.DataFrame({
        "contract_id": c.contractSymbol, "symbol": ticker, "expiration": str(expiration), "strike": c.strike.astype(float),
        "type": c.type, "last": c.lastPrice.astype(float), "mark": ((c.bid + c.ask) / 2).where(quoted, c.lastPrice).astype(float),
        "bid": c.bid.astype(float), "ask": c.ask.astype(float), "volume": c.volume.where(traded).fillna(0).astype("int64"),
        "open_interest": c.openInterest.fillna(0).astype("int64"), "date": str(day),
        "implied_volatility": iv.where(quoted), "delta": norm.cdf(d1) - (c.type == "put"),
        "in_the_money": c.inTheMoney.astype("int64")})


def fetch(ticker: str, day: date) -> pd.DataFrame:
    source, parts = yf.Ticker(ticker), []
    for text in source.options:
        expiration = date.fromisoformat(text)
        if day <= expiration <= day + timedelta(days=200):
            chain = source.option_chain(text)
            parts.append(in_layout(ticker, day, expiration, float(chain.underlying["regularMarketPrice"]), chain.calls, chain.puts))
    if not parts:
        raise RuntimeError(f"Yahoo returned no {ticker} option chain")
    return pd.concat(parts, ignore_index=True)


def save(ticker: str, day: date, chain: pd.DataFrame) -> Path:
    folder = settings.options_dir / ticker.lower()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"options_{day.year}_{day:%m-%d}.parquet"
    chain.to_parquet(path, index=False)
    return path


def load(day: date | None = None, tickers: list[str] | None = None) -> int:
    ready = finished_session()
    day = day or ready
    if day != ready or datetime.now(UTC) >= open_of(next_session(day)):
        raise TooLate(f"The chain for {day} can only be collected between that day's close and the next open.")
    tickers = tickers or [*universe.OPTION_TICKERS, *universe.STOCKS]

    def one(ticker: str) -> int | None:
        try:
            chain = fetch(ticker, day)
            if chain.volume.sum() == 0:
                raise RuntimeError(f"{ticker} shows no trades for {day}")
            row = summarise([str(save(ticker, day, chain))]).reset_index().iloc[-1]
            clean = {k: None if pd.isna(v) else v for k, v in row.to_dict().items()}
            return db.upsert("options_daily", [dict(ticker=ticker) | clean | dict(date=day)], ("ticker", "date"))
        except Exception as e:
            log.warning("%s option snapshot failed: %s", ticker, e)
            return None
    with ThreadPoolExecutor(3) as workers:
        done = list(workers.map(one, tickers))
    failed = [t for t, n in zip(tickers, done, strict=True) if n is None]
    if len(failed) > len(tickers) // 4:
        raise RuntimeError(f"No option snapshot for {', '.join(failed)}")
    return len(tickers) - len(failed)
