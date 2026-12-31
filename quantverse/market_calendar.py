"""NYSE sessions. Holidays are known in advance, so using them does not leak the future."""
from datetime import date, datetime, time, timedelta
from functools import cache
from zoneinfo import ZoneInfo

import pandas as pd
from pandas.tseries.holiday import (
    AbstractHolidayCalendar,
    GoodFriday,
    Holiday,
    USLaborDay,
    USMartinLutherKingJr,
    USMemorialDay,
    USPresidentsDay,
    USThanksgivingDay,
    nearest_workday,
    sunday_to_monday,
)

NEW_YORK = ZoneInfo("America/New_York")


class _NYSE(AbstractHolidayCalendar):
    rules = [
        Holiday("New Year", month=1, day=1, observance=sunday_to_monday),
        USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, start_date="2022-06-19", observance=nearest_workday),
        Holiday("Independence Day", month=7, day=4, observance=nearest_workday),
        USLaborDay, USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]


@cache
def _holidays() -> frozenset[date]:
    return frozenset(d.date() for d in _NYSE().holidays("1999-01-01", "2035-12-31"))


def is_session(day: date) -> bool:
    return day.weekday() < 5 and day not in _holidays()


def next_session(day: date) -> date:
    day += timedelta(days=1)
    while not is_session(day):
        day += timedelta(days=1)
    return day


def close_of(day: date) -> datetime:
    return datetime.combine(day, time(16), NEW_YORK)


def open_of(day: date) -> datetime:
    return datetime.combine(day, time(9, 30), NEW_YORK)


def market_day(moment: pd.Timestamp | datetime) -> date:
    """The session whose close is the first at or after this moment."""
    local = moment.astimezone(NEW_YORK)
    day = local.date()
    if local.time() > time(16) or not is_session(day):
        return next_session(day)
    return day
