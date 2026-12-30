"""Story 4.10: ⚠️ when a Séance of the next days passes the per-run cap (FR18)."""

import uuid
from datetime import date, timedelta

from running.domain.cap_warning import Reference, Upcoming, cap_warnings
from running.domain.parameters import Parameters
from running.domain.session import SessionType

TODAY = date(2027, 1, 11)
P = Parameters()


def seance(days: int, km: float, kind=SessionType.LONG) -> Upcoming:
    return Upcoming(uuid.uuid4(), TODAY + timedelta(days=days), kind, int(km * 1000))


def ran(days_ago: int, km: float, hidden: bool = False) -> Reference:
    return Reference(TODAY - timedelta(days=days_ago), int(km * 1000), hidden)


def test_a_missed_long_run_makes_the_next_one_too_long() -> None:
    # The 14 km long run of last week was missed: 12 km is the longest left.
    nxt = seance(3, 16)
    warnings = cap_warnings([ran(5, 12), ran(2, 8)], [nxt], TODAY, P)
    assert warnings == {
        nxt.id: "16 km : +33 % sur ta plus longue course récente (13,8 km au plus)."
    }


def test_within_the_cap_nothing_is_said() -> None:
    assert cap_warnings([ran(5, 12)], [seance(3, 13.8)], TODAY, P) == {}


def test_only_the_next_seven_days_are_watched() -> None:
    far = seance(7, 20)
    assert cap_warnings([ran(5, 12)], [far], TODAY, P) == {}


def test_a_seance_to_come_counts_as_reference() -> None:
    first, second = seance(1, 14), seance(4, 15)
    warnings = cap_warnings([ran(5, 10)], [first, second], TODAY, P)
    # 15 km after a 14 km Séance stays within 115 %: only the first one is said.
    assert warnings.keys() == {first.id}


def test_the_epreuve_is_never_checked_nor_a_reference() -> None:
    race = seance(2, 42.2, SessionType.RACE)
    after = seance(5, 16)
    warnings = cap_warnings([ran(5, 12)], [race, after], TODAY, P)
    assert race.id not in warnings and after.id in warnings


def test_a_reference_waiting_for_its_feeling_is_not_quoted() -> None:
    nxt = seance(3, 16)
    (message,) = cap_warnings([ran(1, 12, hidden=True)], [nxt], TODAY, P).values()
    assert "12" not in message and "16" not in message
    assert message == "Plus de 115 % de ta plus longue course des 30 jours d'avant."
