"""How much is the next month likely to swing?

Tested on 2012 to 2022: where options trade, their implied volatility beat every model tried here, including ones that
used it as an input. Elsewhere, a small regression on past swings beat simply carrying recent volatility forward.
"""
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

AHEAD = 20                 # sessions
YEAR = 252
PAST = ["day", "week", "month", "quarter", "fall"]
MIN_ROWS = 500


def build(prices: pd.DataFrame) -> pd.DataFrame:
    """One row per session, known at its close. `ahead` is what then happened, and is missing for the last 20."""
    p = prices.astype(float)
    ret = np.log(p.adj_close).diff()
    # The day's range says more about its volatility than its close alone.
    overnight = np.log(p.open * p.adj_close / p.close / p.adj_close.shift(1))
    within = .5 * np.log(p.high / p.low) ** 2 - (2 * np.log(2) - 1) * np.log(p.close / p.open) ** 2
    variance = (overnight ** 2 + within).clip(lower=1e-7)
    out = pd.DataFrame(index=p.index)
    for name, days in (("day", 1), ("week", 5), ("month", 20), ("quarter", 60)):
        out[name] = np.log(variance.rolling(days).mean() * YEAR) / 2
    out["fall"] = ret.rolling(5).sum().clip(upper=0) / np.exp(out["month"])
    out["recent"] = ret.rolling(AHEAD).std() * YEAR ** .5
    out["ahead"] = (ret ** 2).rolling(AHEAD).mean().shift(-AHEAD) ** .5 * YEAR ** .5
    return out


def fit_predict(train: pd.DataFrame, rows: pd.DataFrame) -> pd.Series:
    """Yearly volatility expected over the next 20 sessions, from past swings alone."""
    known = train.dropna(subset=[*PAST, "ahead"])
    target = np.log(known.ahead.clip(lower=.01))
    model = make_pipeline(StandardScaler(), Ridge(alpha=10)).fit(known[PAST], target)
    # Undo the shrinkage that comes from averaging logs, so the forecast is right on average.
    lift = np.exp((target - model.predict(known[PAST])).var() / 2)
    return pd.Series(np.exp(model.predict(rows[PAST])) * lift, rows.index)


def forecast(prices: pd.DataFrame, implied: float | None) -> tuple[float, str] | None:
    """The forecast for the last row, and where it came from. None when there is too little history."""
    if implied is not None and np.isfinite(implied):
        return float(implied), "option prices"
    table = build(prices)
    if table[[*PAST, "ahead"]].dropna().shape[0] < MIN_ROWS or table[PAST].iloc[-1].isna().any():
        return None
    return float(fit_predict(table, table.iloc[[-1]]).iloc[0]), "past swings"
