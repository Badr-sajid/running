"""Stories 3.6 (realistic chrono) and 3.8 (no Plan right after a stop)."""

from datetime import date, timedelta

from running.domain.pace_threshold import Effort
from running.domain.parameters import Parameters
from running.domain.stop import check_stop
from running.domain.vdot import check_chrono, time_for, vdot

P = Parameters()
TODAY = date(2027, 1, 10)
TARGET = TODAY + timedelta(weeks=10)  # 2 VDOT points of progress allowed
RECORD = Effort(TODAY - timedelta(days=20), 10000, 45 * 60, "real")


def test_vdot_follows_daniels_tables() -> None:
    # Daniels' tables: 5 km in 20:00 is VDOT 49.8, 10 km in 45:00 about 45.3.
    assert round(vdot(5000, 1200), 1) == 49.8
    assert round(vdot(10000, 2700), 1) == 45.3
    assert abs(time_for(10000, vdot(10000, 2700)) - 2700) <= 1


def test_an_ambitious_chrono_gives_the_realistic_one_and_the_record() -> None:
    check = check_chrono(10000, 40 * 60, TODAY, TARGET, [RECORD], P)
    assert check.alert
    assert check.record == RECORD
    assert check.realistic_s is not None and 40 * 60 < check.realistic_s < 45 * 60
    assert "10 km en 45:00" in (check.reason or "")


def test_a_chrono_exactly_at_the_limit_gives_no_alert() -> None:
    limit = time_for(10000, vdot(10000, 2700) + 2)
    assert not check_chrono(10000, limit, TODAY, TARGET, [RECORD], P).alert
    assert check_chrono(10000, limit - 5, TODAY, TARGET, [RECORD], P).alert


def test_no_record_in_six_months_invents_nothing() -> None:
    old = Effort(TODAY - timedelta(days=200), 10000, 2700, "real")
    check = check_chrono(10000, 40 * 60, TODAY, TARGET, [old], P)
    assert not check.alert and check.realistic_s is None


def runs_until(last: date, days: int = 60) -> list[date]:
    return [last - timedelta(days=2 * i) for i in range(days // 2)]


def test_thirteen_days_without_running_is_accepted() -> None:
    assert check_stop(runs_until(TODAY - timedelta(days=13)), TODAY, P).allowed


def test_fourteen_days_without_running_is_refused() -> None:
    check = check_stop(runs_until(TODAY - timedelta(days=14)), TODAY, P)
    assert not check.allowed and check.message


def test_after_a_first_run_back_the_app_gives_the_date() -> None:
    before_stop = runs_until(TODAY - timedelta(days=30))
    back = TODAY - timedelta(days=3)
    check = check_stop([*before_stop, back], TODAY, P)
    assert not check.allowed
    assert check.available_on == back + timedelta(days=14)
    since = [back + timedelta(days=2 * i) for i in range(8)]
    assert check_stop([*before_stop, *since], back + timedelta(days=14), P).allowed
