"""evaluate_overload (story 8.2): episodes recorded, never twice, ended when calm."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from support.fakes import ATHLETE, Clock, FakeFacts, FakeStore

from running.application import overload
from running.application.ports.facts import RestDay
from running.application.runner_profile import profile_view
from running.domain.attachment import Attachment, AttachmentStatus
from running.domain.feeling import Feeling, GivenFeeling

TODAY = date(2026, 12, 27)


def rest(recent_hr: int = 56, recent_sleep: int = 27000) -> list[RestDay]:
    """28 days at 50/54 bpm and 7 h/8 h, then the last 7 days."""
    days = []
    start = TODAY - timedelta(days=6 + 28)
    for i in range(28):
        day = start + timedelta(days=i)
        days.append(RestDay(day, (50, 54)[i % 2], (25200, 28800)[i % 2]))
    for i in range(7):
        days.append(RestDay(TODAY - timedelta(days=6 - i), recent_hr, recent_sleep))
    return days


def run(store: FakeStore, rid: str, days_ago: int, value: Feeling, free: bool = False):
    at = datetime(2026, 12, 27, 8, tzinfo=UTC) - timedelta(days=days_ago)
    status = AttachmentStatus.UNPLANNED if free else AttachmentStatus.CONFIRMED
    store.memory.attachments[(ATHLETE, rid)] = Attachment(
        rid, at, at.date(), 8000, None, status, None
    )
    store.memory.feelings[(ATHLETE, rid)] = GivenFeeling(rid, value, at)


def three_hard(store: FakeStore) -> None:
    run(store, "a", 5, Feeling.HARD)
    run(store, "b", 3, Feeling.HARD, free=True)  # a Course libre counts
    run(store, "c", 1, Feeling.HARD)


def setup(hr: int = 56):
    store, clock, facts = FakeStore(), Clock(), FakeFacts()
    facts.rest = rest(hr)
    return store, clock, facts


def test_three_hard_runs_and_a_degraded_signal_record_an_episode():
    store, clock, facts = setup()
    three_hard(store)
    episode = overload.evaluate(store, facts, clock, ATHLETE)
    assert episode is not None
    assert episode.triggered_on == TODAY and episode.open
    assert episode.hard_runs == ("a", "b", "c")
    [m] = episode.measured
    assert (m.name, m.gap, m.recent, m.mean) == ("resting_hr", 2.0, 56, 52)
    # Observation only: shown in the Profil, no proposal, the Plan untouched.
    assert store.memory.proposals == {}
    view = profile_view(store, facts, facts, clock, ATHLETE)
    assert [e.id for e in view.episodes] == [episode.id]


def test_hard_runs_without_a_signal_or_a_signal_without_them_record_nothing():
    store, clock, facts = setup(hr=52)
    three_hard(store)
    assert overload.evaluate(store, facts, clock, ATHLETE) is None
    store, clock, facts = setup()
    run(store, "a", 5, Feeling.HARD)
    run(store, "b", 3, Feeling.NORMAL)
    run(store, "c", 1, Feeling.HARD)
    assert overload.evaluate(store, facts, clock, ATHLETE) is None
    assert store.memory.episodes == {}


def test_an_open_episode_is_not_recorded_twice():
    store, clock, facts = setup()
    three_hard(store)
    overload.evaluate(store, facts, clock, ATHLETE)
    run(store, "d", 0, Feeling.HARD)  # even a new 🥵
    assert overload.evaluate(store, facts, clock, ATHLETE) is None
    assert len(store.memory.episodes) == 1


def test_the_episode_ends_when_the_signals_are_back():
    store, clock, facts = setup()
    three_hard(store)
    episode = overload.evaluate(store, facts, clock, ATHLETE)
    facts.rest = rest(52)
    clock.instant += timedelta(days=1)
    overload.evaluate(store, facts, clock, ATHLETE)
    [(_, ended)] = store.memory.episodes.values()
    assert ended.id == episode.id and ended.ended_on == TODAY + timedelta(days=1)


def test_a_new_episode_needs_a_new_fact():
    store, clock, facts = setup()
    three_hard(store)
    overload.evaluate(store, facts, clock, ATHLETE)
    # Ended by an easy run, then the same three 🥵 and the same gap: nothing new.
    ((who, first),) = store.memory.episodes.values()
    store.memory.episodes[first.id] = (who, replace(first, ended_on=TODAY))
    assert overload.evaluate(store, facts, clock, ATHLETE) is None
    # A signal that worsens is a new fact.
    facts.rest = rest(58)
    episode = overload.evaluate(store, facts, clock, ATHLETE)
    assert episode is not None and episode.measured[0].gap == 3.0
    store.memory.episodes[episode.id] = (who, replace(episode, ended_on=TODAY))
    # So is a new 🥵.
    run(store, "d", 0, Feeling.HARD)
    assert overload.evaluate(store, facts, clock, ATHLETE) is not None
