from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from quantverse.ingest import options as option_ingest
from quantverse.ingest.sample import FOLDER
from quantverse.replay import NotAvailable
from quantverse.services import gaps, moves, options, risk
from quantverse.services.day import SERVICES, report

CRASH = date(2020, 3, 16)


@pytest.mark.parametrize("service", SERVICES)
def test_every_finding_cites_listed_evidence(service):
    r = SERVICES[service]("SPY", CRASH)
    listed = {e.id for e in r.evidence}
    assert r.findings and all(f.evidence and set(f.evidence) <= listed for f in r.findings)
    assert all(e.at is None or e.at <= r.known_until for e in r.evidence)


def test_return_parts_recover_known_betas():
    rng = np.random.default_rng(1)
    spy, extra, own = rng.normal(0, .01, 121), rng.normal(0, .005, 121), rng.normal(0, .002, 121)
    own[-1] = .05
    frame = pd.DataFrame({"X": 1.5 * spy + .8 * extra + own, "SPY": spy, "XLK": spy + extra})
    parts, size = moves.split_return(frame, "X", "XLK")
    assert parts["market"] + parts["sector"] + parts["own"] == pytest.approx(parts["total"])
    assert parts["own"] == pytest.approx(.05, abs=.003)
    assert size > 15


def test_emergency_rate_cut_explains_the_next_session():
    r = moves.report("SPY", CRASH)
    assert r.parts.total < -10 and r.big
    assert "15 March 2020 (emergency)" in r.causes[0].title


def test_the_story_most_outlets_cover_ranks_first():
    titles = ["Boeing wins small supplier contract", "Boeing falls after Ethiopian crash", "Ethiopian crash hits Boeing",
              "Second crash puts Boeing under scrutiny", "Boeing target raised at Argus"]
    shares = moves.topic_share(titles)
    assert min(shares[1:3]) > max(shares[0], shares[4])


def test_gap_ignores_dividends():
    days = [date(2020, 1, 1) + timedelta(days=i) for i in range(400)]
    close = np.full(400, 100.0)
    close[200:] = 98.0                                   # a 2 dollar dividend, nothing else
    adjusted = np.full(400, 98.0)
    prices = pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "adj_close": adjusted,
                           "volume": 1}, index=pd.Index(days, name="date"))
    assert gaps.build(prices, days[-1] + timedelta(days=1)).gap.dropna().abs().max() < 1e-12


def test_gap_flags_the_release_due_next_morning():
    r = gaps.report("SPY", date(2020, 3, 5))
    assert (r.release, r.next_session) == ("jobs", date(2020, 3, 6))
    assert r.range_low < 0 < r.range_high and 0 < r.chance_large < 100


def test_loss_limits_widen_in_the_crash():
    calm, crash = risk.report("SPY", date(2020, 1, 17)), risk.report("SPY", CRASH)
    assert crash.loss_limit_95 > 5 * calm.loss_limit_95
    assert crash.level == "high" and crash.loss_limit_99 > crash.loss_limit_95


def test_option_summary_matches_the_raw_chain():
    chain = pd.read_parquet(FOLDER / "options_SPY_2020.parquet")
    chain = chain[chain.date == "2020-03-16"]
    row = option_ingest.summarise([str(FOLDER / "options_SPY_2020.parquet")]).loc["2020-03-16"]
    assert row.put_volume == chain[chain.type == "put"].volume.sum()
    assert .5 < row.iv_30 < 1.2


def test_unusual_contracts_trade_above_open_interest():
    found = options.report("SPY", CRASH).contracts
    assert found and all(c.volume > c.open_interest and c.times_normal >= 5 for c in found)


def test_options_headline_mentions_extremes_when_volume_is_normal():
    r = options.report("SPY", date(2020, 4, 9))
    named = "implied volatility" in r.headline
    assert named == (next(m for m in r.metrics if m.name == "iv_30").percentile >= options.UNUSUAL)
    assert "implied volatility" in options.report("SPY", CRASH).headline


def test_percentile_compares_only_with_earlier_days():
    ranks = options.trailing_percentile(pd.Series(np.arange(100.0)))
    assert ranks.iloc[:60].isna().all() and (ranks.iloc[60:] == 100).all()


def test_missing_data_is_reported_not_invented():
    with pytest.raises(NotAvailable, match="No prices are loaded for AAPL"):
        options.report("AAPL")
    day = report("QQQ", CRASH)                           # the sample has no QQQ chains
    assert day.options.status == "not_available" and "not on this machine" in day.options.reason
    assert day.risk.level == "high"
