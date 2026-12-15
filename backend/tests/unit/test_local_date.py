from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest

from running.domain.local_date import local_date

PARIS = ZoneInfo("Europe/Paris")


def test_late_utc_evening_is_next_day_in_paris() -> None:
    instant = datetime(2026, 12, 15, 23, 30, tzinfo=UTC)

    assert local_date(instant, PARIS) == date(2026, 12, 16)


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValueError):
        local_date(datetime(2026, 12, 15, 23, 30), PARIS)