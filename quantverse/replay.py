"""The replay date. Services read market data only through this class.

A Replay fixes one trading day. Everything it returns was public by that day's 4 pm New York close.
"""
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd

from . import db
from .market_calendar import close_of, next_session


class NotAvailable(Exception):
    """The data needed for an answer is not loaded. Carries what the user can do about it."""

    def __init__(self, reason: str, nearest_date: date | None = None):
        super().__init__(reason)
        self.reason, self.nearest_date = reason, nearest_date


@dataclass(frozen=True)
class Replay:
    requested: date
    day: date

    @classmethod
    def at(cls, ticker: str, requested: date | None = None) -> "Replay":
        """Snap to the last trading day on or before the requested date (default: latest loaded)."""
        row = db.query("SELECT min(date) lo, max(date) hi, max(date) FILTER (WHERE date <= %s) AS day "
                       "FROM prices WHERE ticker = %s", (requested or date.max, ticker))[0]
        if row["lo"] is None:
            raise NotAvailable(f"No prices are loaded for {ticker}.")
        if row["day"] is None:
            raise NotAvailable(f"{ticker} prices start on {row['lo']}.", row["lo"])
        if requested and (requested - row["hi"]).days > 5:
            raise NotAvailable(f"{ticker} prices end on {row['hi']}.", row["hi"])
        return cls(requested or row["day"], row["day"])

    @property
    def cutoff(self) -> datetime:
        return close_of(self.day)

    @property
    def next_day(self) -> date:
        return next_session(self.day)

    def prices(self, ticker: str, days: int = 100_000) -> pd.DataFrame:
        df = db.frame("SELECT * FROM (SELECT date, open, high, low, close, adj_close, volume FROM prices "
                      "WHERE ticker = %s AND date <= %s ORDER BY date DESC LIMIT %s) p ORDER BY date",
                      (ticker, self.day, days))
        return df.set_index("date")

    def returns(self, tickers: list[str], days: int) -> pd.DataFrame:
        """Daily total returns, one column per ticker, ending on the replay day."""
        df = db.frame("SELECT ticker, date, adj_close FROM prices WHERE ticker = ANY(%s) AND date <= %s "
                      "AND date > %s::date - %s", (tickers, self.day, self.day, int(days * 1.6) + 10))
        wide = df.pivot(index="date", columns="ticker", values="adj_close").sort_index()
        return wide.pct_change(fill_method=None).iloc[1:].tail(days)

    def options_daily(self, ticker: str, days: int = 100_000) -> pd.DataFrame:
        df = db.frame("SELECT * FROM (SELECT * FROM options_daily WHERE ticker = %s AND date <= %s "
                      "ORDER BY date DESC LIMIT %s) o ORDER BY date", (ticker, self.day, days))
        return df.drop(columns="ticker").set_index("date")

    def events(self, since: datetime, ticker: str | None = None, kinds: list[str] | None = None) -> list[dict]:
        """Events after `since` and public by the cutoff: market-wide ones plus the ticker's own."""
        return db.query(
            "SELECT id, kind, ticker, occurred_at, title, detail, source, url, payload FROM events "
            "WHERE occurred_at > %(since)s AND occurred_at <= %(cutoff)s "
            "AND (ticker IS NULL OR ticker = %(ticker)s) "
            "AND (%(kinds)s::text[] IS NULL OR kind = ANY(%(kinds)s)) ORDER BY occurred_at",
            {"since": since, "cutoff": self.cutoff, "ticker": ticker, "kinds": kinds})
