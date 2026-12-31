"""The queue, option snapshots, company results and the brief."""
from datetime import UTC, date, datetime

import pandas as pd
import pytest

from quantverse import db, worker
from quantverse.ingest import results, snapshots
from quantverse.ingest.options import summarise
from quantverse.services import brief, options, volatility

DAY = date(2020, 3, 16)


@pytest.fixture(autouse=True)
def empty_queue():
    yield
    db.execute("DELETE FROM jobs")
    db.execute("DELETE FROM briefs")


def fake_jobs(monkeypatch, **jobs):
    monkeypatch.setattr(worker, "DAILY", jobs)
    worker.enqueue(DAY)


def test_queueing_twice_adds_nothing(monkeypatch):
    fake_jobs(monkeypatch, a=lambda d: {}, b=lambda d: {})
    assert worker.enqueue(DAY) == 0


def test_jobs_run_in_order_and_wait_for_each_other(monkeypatch):
    fake_jobs(monkeypatch, a=lambda d: {}, b=lambda d: {})
    first = worker.claim()
    assert first["kind"] == "a" and worker.claim() is None
    worker.work(first)
    assert worker.claim()["kind"] == "b"


def test_a_job_survives_its_worker_dying(monkeypatch):
    fake_jobs(monkeypatch, a=lambda d: {"rows": 1})
    worker.claim()                                    # this worker now "dies"
    assert worker.claim() is None
    db.execute("UPDATE jobs SET lease_until = now() - interval '1 second'")
    again = worker.claim()
    assert again["tries"] == 2 and worker.work(again) == "done"


def test_a_failing_job_retries_later_then_gives_up_and_lets_the_rest_run(monkeypatch):
    def fail(_):
        raise RuntimeError("the site is down")
    fake_jobs(monkeypatch, a=fail, b=lambda d: {})
    for expected in ("queued", "queued", "failed"):
        assert worker.work(worker.claim()) == expected
        assert expected == "failed" or worker.claim() is None      # it waits before trying again
        db.execute("UPDATE jobs SET run_after = now()")
    assert worker.claim()["kind"] == "b"
    assert db.query("SELECT detail FROM jobs WHERE kind = 'a'")[0]["detail"] == "the site is down"


def test_quality_reports_bad_rows():
    assert "impossible prices" not in worker.quality(DAY)["problems"]
    db.execute("UPDATE prices SET low = high + 1 WHERE ticker = 'IWM' AND date = %s", (DAY,))
    try:
        assert worker.quality(DAY)["problems"]["impossible prices"] == ["IWM 2020-03-16"]
    finally:
        db.execute("UPDATE prices SET low = least(open, close) WHERE ticker = 'IWM' AND date = %s", (DAY,))


@pytest.mark.parametrize("now, day", [
    (datetime(2024, 6, 12, 19, 59, tzinfo=UTC), date(2024, 6, 11)),     # still open
    (datetime(2024, 6, 12, 20, 21, tzinfo=UTC), date(2024, 6, 12)),     # closed, quotes settled
    (datetime(2024, 6, 16, 12, 0, tzinfo=UTC), date(2024, 6, 14))])     # Sunday
def test_the_last_finished_session(now, day):
    assert snapshots.finished_session(now) == day


def test_a_missed_chain_is_never_mislabelled():
    with pytest.raises(snapshots.TooLate):
        snapshots.load(DAY)


def test_snapshots_fit_the_historical_layout(tmp_path):
    def side(kind):
        return pd.DataFrame(dict(contractSymbol=[f"X{kind}1", f"X{kind}2"], lastTradeDate=["2024-06-12T15:00Z", "2024-06-11T15:00Z"],
                                 strike=[100., 101.], lastPrice=[2., 2.], bid=[1.9, 1.9], ask=[2.1, 2.1], volume=[50., 70.],
                                 openInterest=[10., None], impliedVolatility=[.2, .2], inTheMoney=[True, False]))
    chain = snapshots.in_layout("X", date(2024, 6, 12), date(2024, 7, 12), 100, side("C"), side("P"))
    assert chain.volume.tolist() == [50, 0, 50, 0]                      # yesterday's trades don't count as today's
    assert chain.delta[0] == pytest.approx(.51, abs=.01) and chain.delta[2] == pytest.approx(-.49, abs=.01)
    chain.to_parquet(tmp_path / "x.parquet")
    row = summarise([str(tmp_path / "x.parquet")]).iloc[0]
    assert (row.call_volume, row.put_volume, round(row.iv_30, 3)) == (50, 50, .2)


def test_history_is_not_compared_across_a_hole():
    days = [date(2024, 1, d) for d in range(1, 11)] + [date(2025, 1, d) for d in range(1, 4)]
    kept = options.unbroken(pd.DataFrame({"iv_30": range(13)}, index=days))
    assert list(kept.index) == days[-3:]


def test_results_keep_the_first_report_and_ignore_later_restatements():
    def value(val, filed, accn, start="2020-01-01", end="2020-03-31"):
        return dict(start=start, end=end, val=val, filed=filed, accn=accn, form="10-Q")
    body = {"Revenues": {"units": {"USD": [value(100, "2020-05-01", "a"), value(90, "2021-05-01", "b"),
                                           value(300, "2020-05-01", "a", start="2019-07-01"),               # nine months, not a quarter
                                           value(50, "2021-05-01", "b", "2019-01-01", "2019-03-31")]}}}     # only seen a year late
    rows = results.parse("X", body, {})
    assert [(r["value"], r["filing_id"]) for r in rows] == [(100.0, "sec-a")]
    assert rows[0]["filed_at"].hour == 23                               # exact time unknown, so assume the end of the day


def test_brief_ranks_the_crash_and_skips_what_it_cannot_judge():
    b = brief.report(DAY)
    assert b.picks[0].ticker == "SPY" and "NVDA" in b.skipped
    listed = {e.id for e in b.evidence}
    assert all(e in listed for p in b.picks for f in p.reasons for e in f.evidence)


def test_volatility_forecast_uses_only_the_past():
    prices = db.frame("SELECT date, open, high, low, close, adj_close, volume FROM prices WHERE ticker = 'SPY' ORDER BY date").set_index("date")
    whole, cut = volatility.build(prices), volatility.build(prices[prices.index <= DAY])
    pd.testing.assert_frame_equal(whole.loc[:DAY, volatility.PAST], cut[volatility.PAST])
    value, basis = volatility.forecast(prices[prices.index <= DAY], None)
    assert basis == "past swings" and .3 < value < 2
    assert volatility.forecast(prices, .25) == (.25, "option prices")
