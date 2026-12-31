"""Summarise raw option chains into one row per ticker and day."""
import duckdb
import numpy as np
import pandas as pd

from .. import db, universe
from ..config import settings

# The source writes 0.01488 when it could not solve for implied volatility.
VALID_IV = "implied_volatility BETWEEN 0.02 AND 4"


def chain_files(ticker: str, years: range | None = None) -> list[str]:
    folder = settings.options_dir / ticker.lower()
    files = sorted(folder.glob("options_*.parquet"))
    return [str(f) for f in files if years is None or int(f.stem.split("_")[1]) in years]


def _at_maturity(curve: pd.DataFrame, target: int) -> pd.Series:
    """Interpolate each day's values to a fixed number of days ahead; blank if out of range."""
    def one(g: pd.DataFrame) -> float:
        if len(g) == 0 or g.dte.min() > target * 1.5 or g.dte.max() < target * 0.6:
            return np.nan
        return float(np.interp(target, g.dte, g.value))
    curve = curve.dropna()
    if curve.empty:
        return pd.Series(dtype=float)
    return curve.sort_values("dte").groupby("date")[["dte", "value"]].apply(one)


def summarise(files: list[str]) -> pd.DataFrame:
    con = duckdb.connect()
    con.execute("CREATE VIEW o AS SELECT date::DATE AS date, date_diff('day', date::DATE, expiration::DATE) AS dte, "
                "type, abs(delta) AS ad, implied_volatility, volume, open_interest, mark "
                "FROM read_parquet(?, union_by_name=true)".replace("?", repr(files)))
    daily = con.sql("""
        SELECT date,
          sum(volume) FILTER (type='call')::BIGINT AS call_volume, sum(volume) FILTER (type='put')::BIGINT AS put_volume,
          sum(open_interest) FILTER (type='call')::BIGINT AS call_oi, sum(open_interest) FILTER (type='put')::BIGINT AS put_oi,
          sum(volume*mark*100) FILTER (type='call') AS call_premium, sum(volume*mark*100) FILTER (type='put') AS put_premium,
          sum(volume) FILTER (volume > open_interest) / nullif(sum(volume), 0) AS opening_share,
          sum(volume) FILTER (dte = 0) / nullif(sum(volume), 0) AS zero_dte_share
        FROM o GROUP BY date ORDER BY date""").df().set_index("date")
    curves = con.sql(f"""
        SELECT date, dte,
          avg(implied_volatility) FILTER (ad BETWEEN .4 AND .6) AS atm,
          avg(implied_volatility) FILTER (type='put' AND ad BETWEEN .2 AND .3)
            - avg(implied_volatility) FILTER (type='call' AND ad BETWEEN .2 AND .3) AS skew
        FROM o WHERE {VALID_IV} AND dte BETWEEN 5 AND 200 GROUP BY ALL""").df()
    atm = curves[["date", "dte", "atm"]].rename(columns={"atm": "value"})
    skew = curves[["date", "dte", "skew"]].rename(columns={"skew": "value"})
    daily["iv_30"] = _at_maturity(atm, 30)
    daily["skew_30"] = _at_maturity(skew, 30)
    daily["term_slope"] = _at_maturity(atm, 90) - daily["iv_30"]
    counts = ["call_volume", "put_volume", "call_oi", "put_oi"]
    daily[counts] = daily[counts].fillna(0).astype("int64")
    daily["opening_share"] = daily["opening_share"].fillna(0)
    daily["zero_dte_share"] = daily["zero_dte_share"].fillna(0)
    return daily


def load(tickers: list[str] | None = None) -> int:
    total = 0
    for ticker in tickers or universe.OPTION_TICKERS:
        files = chain_files(ticker)
        if not files:
            raise FileNotFoundError(f"No option chains for {ticker} in {settings.options_dir}")
        df = summarise(files).reset_index()
        df["date"] = df["date"].dt.date
        rows = df.astype(object).where(df.notna(), None).to_dict("records")
        total += db.upsert("options_daily", [dict(ticker=ticker) | r for r in rows], ("ticker", "date"))
    return total
