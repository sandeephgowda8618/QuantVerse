"""Daily prices from Yahoo: split-adjusted OHLC plus a dividend-adjusted close."""
from datetime import UTC, datetime

import yfinance as yf

from .. import db, universe
from ..market_calendar import close_of


def load(tickers: list[str] | None = None, start: str = "2007-01-01") -> int:
    tickers = tickers or [a["ticker"] for a in universe.assets()]
    data = yf.download(tickers, start=start, auto_adjust=False, group_by="ticker", progress=False, threads=8)
    total, missing = 0, []
    for ticker in tickers:
        df = data[ticker].dropna(subset=["Open", "High", "Low", "Close", "Adj Close"])
        df = df[(df[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]
        df = df[[close_of(d.date()) < datetime.now(UTC) for d in df.index]]  # drop a session still in progress
        if df.empty:
            missing.append(ticker)
            continue
        total += db.upsert("prices", [
            dict(ticker=ticker, date=d.date(), open=float(o), high=float(h), low=float(lo), close=float(c),
                 adj_close=float(a), volume=int(v), source="yahoo")
            for d, o, h, lo, c, a, v in df[["Open", "High", "Low", "Close", "Adj Close", "Volume"]].itertuples()
        ], ("ticker", "date"))
    if missing:
        raise RuntimeError(f"Yahoo returned nothing for {', '.join(missing)}; the other tickers were saved")
    return total
