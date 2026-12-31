"""The four checks. Thresholds come from the services and were not tuned on these results."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import chi2

from .. import universe
from ..replay import NotAvailable, Replay
from ..services import gaps as gap_service
from ..services import moves as move_service
from ..services import options as option_service
from ..services import risk as risk_service
from . import interval

FAR = date(2100, 1, 1)


def _all(ticker: str) -> Replay:
    return Replay(FAR, FAR)


def _months(index) -> np.ndarray:
    return np.array([f"{d:%Y-%m}" for d in index])


def options() -> dict:
    """Do unusual days come before bigger moves than other days, beyond what option prices already expected?"""
    parts = []
    for ticker in universe.OPTION_TICKERS:
        replay = _all(ticker)
        table = option_service.features(replay.options_daily(ticker))
        close = replay.prices(ticker).adj_close
        table["unusual"] = option_service.trailing_percentile(table.activity) >= option_service.UNUSUAL
        table["judged"] = option_service.trailing_percentile(table.activity).notna()
        table["move"] = (close.shift(-5) / close - 1).abs().reindex(table.index) * 100
        table["against_iv"] = table.move / (table.iv_30 * (5 / 252) ** .5 * 100)
        parts.append(table[table.judged].dropna(subset=["move", "against_iv"]))
    data = pd.concat(parts)
    result = {"question": "Is the 5-day move after an unusual day bigger than after other days?", "days": len(data)}
    for name, group in (("unusual", data[data.unusual]), ("other", data[~data.unusual])):
        result[name] = {"days": len(group), "average_move_pct": round(group.move.mean(), 3),
                        "move_against_iv": round(group.against_iv.mean(), 3),
                        "move_against_iv_range": interval(group.against_iv.to_numpy(), _months(group.index))}
    return result


# Moves with a widely reported cause, written down before the service was run on them.
# "none" means the cause (tariffs, a crash, Brexit) is not in any loaded source, so the right answer is "not found".
KNOWN = [
    ("NVDA", "2023-05-25", "results"), ("META", "2022-02-03", "results"), ("META", "2022-10-27", "results"),
    ("META", "2023-02-02", "results"), ("NFLX", "2022-01-21", "results"), ("NFLX", "2022-04-20", "results"),
    ("AMZN", "2022-04-29", "results"), ("INTC", "2024-08-02", "results"), ("TSLA", "2024-10-24", "results"),
    ("CRM", "2024-05-30", "results"), ("UNH", "2025-04-17", "results"), ("GOOGL", "2024-04-26", "results"),
    ("NKE", "2024-06-28", "results"), ("ORCL", "2025-09-10", "results"), ("AAPL", "2019-01-03", "results"),
    ("DIS", "2022-11-09", "results"), ("SPY", "2022-09-13", "cpi"), ("SPY", "2022-11-10", "cpi"),
    ("QQQ", "2022-11-10", "cpi"), ("IWM", "2023-11-14", "cpi"), ("SPY", "2024-12-18", "fomc"),
    ("SPY", "2020-03-03", "fomc"), ("SPY", "2020-03-16", "fomc"), ("IWM", "2024-08-02", "jobs"),
    ("BA", "2019-03-11", "none"), ("NVDA", "2025-01-27", "none"), ("SPY", "2016-06-24", "none"),
    ("SPY", "2025-04-03", "none"), ("SPY", "2018-02-05", "none"), ("SPY", "2015-08-24", "none"),
]


def _top_cause(ticker: str, day: date) -> tuple[str, float]:
    replay = Replay.at(ticker, day)
    parts, own_size, _, events = move_service.analyse(replay, ticker)
    causes = move_service.rank_causes([e for e in events if e["kind"] != "news"], parts, own_size)
    if not causes:
        return "none", own_size
    event = next(e for e in events if e["id"] == causes[0].evidence_id)
    if event["kind"] == "filing":
        return ("results" if "2.02" in event["payload"].get("items", []) else "filing"), own_size
    return event["kind"], own_size


def moves() -> dict:
    """Is the cause right on known days, and do causes appear mostly on days that need one?"""
    answers = [(t, d, want, _top_cause(t, date.fromisoformat(d))[0]) for t, d, want in KNOWN]
    wrong = [f"{t} {d}: expected {want}, got {got}" for t, d, want, got in answers if want != got]
    rng, days = np.random.default_rng(7), []
    for ticker in universe.STOCKS:
        r = _all(ticker).prices(ticker).adj_close.pct_change()
        size = (r / r.shift(1).rolling(60).std()).iloc[200:].abs().dropna()
        for pool in (size[size >= 3.5].index, size[size < 1].index):
            days += [(ticker, d) for d in rng.choice(pool, min(25, len(pool)), replace=False)]
    with ThreadPoolExecutor(6) as workers:
        found = list(workers.map(lambda x: _top_cause(*x), days))
    own = np.array([abs(s) for _, s in found])
    results = np.array([k == "results" for k, _ in found])
    big, calm = own >= 3, own < 1
    return {
        "question": "Does the top cause match known days? Do earnings show up on big stock-specific days, not calm ones?",
        "known_days": len(KNOWN), "correct": len(KNOWN) - len(wrong), "wrong": wrong,
        "big_days": int(big.sum()), "big_days_with_results_pct": round(results[big].mean() * 100, 1),
        "calm_days": int(calm.sum()), "calm_days_with_results_pct": round(results[calm].mean() * 100, 1)}


def gaps() -> dict:
    """Refit once a year on the past only, predict the next year, and compare with the usual rate."""
    tickers = [*universe.INDEX_ETFS, "XLF", "XLE", "AAPL", "JPM", "WMT"]
    parts = []
    for ticker in tickers:
        replay = _all(ticker)
        prices = replay.prices(ticker)
        options_daily = replay.options_daily(ticker)
        iv = options_daily.iv_30.reindex(prices.index) if len(options_daily) else None
        table = gap_service.build(prices, FAR, iv).iloc[:-1]
        years = pd.Series([d.year for d in table.index], table.index)
        for year in range(2012, 2026):
            train, test = table[years < year], table[years == year].dropna(subset=["gap", "large", "scale", "day_move"])
            out = gap_service.fit_predict(train, test).join(test[["gap", "large", "usual_up", "cpi", "jobs", "fomc"]])
            parts.append(out.assign(ticker=ticker))
    data = pd.concat(parts)
    large, up = data.gap.abs() > data.large, data.gap > 0
    release = (data[["cpi", "jobs", "fomc"]] == 1).any(axis=1)

    def score(chance, usual, happened, mask) -> dict:
        ours, base = ((chance - happened) ** 2)[mask], ((usual - happened) ** 2)[mask]
        gain = (base - ours).to_numpy()
        return {"sessions": int(mask.sum()), "error": round(ours.mean(), 4), "usual_rate_error": round(base.mean(), 4),
                "improvement_pct": round((1 - ours.mean() / base.mean()) * 100, 1),
                "gain_range": interval(gain, _months(ours.index))}

    everything = pd.Series(True, data.index)
    inside = (data.gap >= data.range_low) & (data.gap <= data.range_high)
    return {"question": "Are the odds better than always quoting the usual rate? (squared error, lower is better)",
            "tested": f"2012 to 2025, {', '.join(tickers)}",
            "large_gap": score(data.chance_large, .2, large, everything),
            "large_gap_release_days": score(data.chance_large, .2, large, release),
            "direction": score(data.chance_up, data.usual_up, up, everything),
            "range_meant_to_hold_pct": 80, "range_held_pct": round(inside.mean() * 100, 1),
            "range_held_release_days_pct": round(inside[release].mean() * 100, 1)}


def risk() -> dict:
    """Are losses beyond the limit as rare as promised?"""
    result = {"question": "How often was the next-day loss worse than the limit?"}
    frames = {}
    for asset in universe.assets():
        ticker = asset["ticker"]
        try:
            r = _all(ticker).prices(ticker).adj_close.pct_change().dropna()
        except NotAvailable:
            continue
        limits = risk_service.loss_limits(r, risk_service.forecast_volatility(r)).shift(1)
        frames[ticker] = pd.DataFrame({q: (r < limits[q])[limits[q].notna()] for q in limits})
    for q, name in ((.05, "limit_95"), (.01, "limit_99")):
        rates, passed = [], 0
        for f in frames.values():
            n, k = len(f), int(f[q].sum())
            p = k / n
            stat = -2 * ((n - k) * np.log((1 - q) / (1 - p)) + k * np.log(q / p)) if k else 99
            passed += chi2.sf(stat, 1) > .01
            rates.append(p * 100)
        spy = frames["SPY"][q]
        result[name] = {"promised_pct": q * 100, "average_pct": round(float(np.mean(rates)), 2),
                        "lowest_pct": round(min(rates), 2), "highest_pct": round(max(rates), 2),
                        "spy_pct": round(spy.mean() * 100, 2), "spy_days": len(spy),
                        "tickers": len(rates), "tickers_passing_kupiec_test": int(passed)}
    return result
