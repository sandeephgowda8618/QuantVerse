"""The promise the product rests on: an answer for a day uses nothing published after that day."""
from datetime import date, datetime

import pytest

from quantverse import db
from quantverse.api.app import assets
from quantverse.market_calendar import NEW_YORK, is_session, market_day, next_session
from quantverse.replay import NotAvailable, Replay
from quantverse.services.day import SERVICES

DAYS = [date(2020, 2, 28), date(2020, 3, 16), date(2020, 4, 9)]


class Undo(Exception):
    pass


@pytest.mark.parametrize("day", DAYS)
@pytest.mark.parametrize("service", SERVICES)
def test_future_data_never_changes_an_answer(service, day):
    with_future = SERVICES[service]("SPY", day)
    with pytest.raises(Undo), db.connection() as conn, conn.transaction():
        conn.execute("DELETE FROM prices WHERE date > %s", (day,))
        conn.execute("DELETE FROM options_daily WHERE date > %s", (day,))
        conn.execute("DELETE FROM events WHERE occurred_at > %s", (Replay(day, day).cutoff,))
        without_future = SERVICES[service]("SPY", day)
        raise Undo
    assert with_future == without_future


def test_the_leak_test_can_fail():
    """Past data must matter, or the test above would prove nothing."""
    before = SERVICES["risk"]("SPY", DAYS[1])
    with pytest.raises(Undo), db.connection() as conn, conn.transaction():
        conn.execute("UPDATE prices SET adj_close = adj_close * 2 WHERE ticker = 'SPY' AND date = %s", (DAYS[1],))
        after = SERVICES["risk"]("SPY", DAYS[1])
        raise Undo
    assert before != after


def test_weekend_uses_friday():
    assert Replay.at("SPY", date(2020, 3, 15)).day == date(2020, 3, 13)


@pytest.mark.parametrize("requested, nearest", [(date(2010, 1, 4), date(2016, 1, 4)), (date(2024, 1, 2), date(2020, 6, 30))])
def test_outside_coverage_offers_the_nearest_day(requested, nearest):
    with pytest.raises(NotAvailable) as e:
        Replay.at("SPY", requested)
    assert e.value.nearest_date == nearest


def test_calendar_matches_real_sessions():
    real = {r["date"] for r in db.query("SELECT date FROM prices WHERE ticker = 'SPY'")}
    days = [date.fromordinal(n) for n in range(min(real).toordinal(), max(real).toordinal() + 1)]
    assert {d for d in days if is_session(d)} - real == {date(2018, 12, 5)}  # closed for President Bush's funeral
    assert next_session(date(2020, 4, 9)) == date(2020, 4, 13)               # Good Friday


def test_news_after_the_close_belongs_to_the_next_session():
    assert market_day(datetime(2020, 3, 13, 15, 59, tzinfo=NEW_YORK)) == date(2020, 3, 13)
    assert market_day(datetime(2020, 3, 13, 16, 1, tzinfo=NEW_YORK)) == date(2020, 3, 16)


def test_a_first_snapshot_is_not_the_latest_readable_options_day():
    """One new day after a long hole has nothing to be compared with, so pages must not open on it."""
    before = {a["ticker"]: a["options_last_day"] for a in assets()}
    with pytest.raises(Undo), db.connection() as conn, conn.transaction():
        for ticker in ("SPY", "AAPL"):
            conn.execute("INSERT INTO options_daily (ticker, date, call_volume, put_volume, call_oi, put_oi) "
                         "VALUES (%s, '2026-12-31', 1, 1, 1, 1)", (ticker,))
        after = {a["ticker"]: a["options_last_day"] for a in assets()}
        raise Undo
    assert before["SPY"] == date(2020, 6, 30) and before["AAPL"] is None
    assert after == before
