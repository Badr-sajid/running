"""Story 4.1: a run finds its Séance on its own (FR11, AD-22)."""

import uuid
from dataclasses import replace
from datetime import date, datetime

from running.domain.attachment import (
    Attachment,
    AttachmentStatus,
    Candidate,
    Reason,
    Run,
    attach,
)
from running.domain.parameters import Parameters
from running.domain.plan import WorkoutStatus

P = Parameters()
MON = date(2027, 3, 1)


def run(rid: str, day: date, km: float, hour: int = 18, minute: int = 0) -> Run:
    started = datetime(day.year, day.month, day.day, hour, minute)
    return Run(rid, started, day, int(km * 1000))


def workout(
    day: date, km: float = 10, kind: str = "easy", status=WorkoutStatus.PLANNED
) -> Candidate:
    return Candidate(uuid.uuid7(), day, kind, int(km * 1000), status)


def by_id(decisions) -> dict[str, Attachment]:
    return {a.icu_activity_id: a for a in decisions.attachments}


def test_a_run_of_the_day_is_attached_and_the_seance_done() -> None:
    w = workout(MON)
    d = attach([run("a", MON, 10)], [w], [], P)
    (a,) = d.attachments
    assert (a.workout_id, a.status, a.reason) == (
        w.workout_id,
        AttachmentStatus.CONFIRMED,
        Reason.SAME_DAY,
    )
    assert d.done == [w.workout_id]


def test_the_longest_of_two_runs_wins_even_second() -> None:
    w = workout(MON)
    first = attach([run("short", MON, 6, hour=7)], [w], [], P)
    assert by_id(first)["short"].status is AttachmentStatus.CONFIRMED

    second = attach([run("long", MON, 12, hour=19)], [w], first.attachments, P)
    rows = by_id(second)
    assert rows["long"].workout_id == w.workout_id
    assert rows["long"].status is AttachmentStatus.CONFIRMED
    assert rows["short"].status is AttachmentStatus.UNPLANNED
    assert rows["short"].workout_id is None


def test_the_longest_wins_when_both_arrive_in_one_sync() -> None:
    w = workout(MON)
    d = attach(
        [run("long", MON, 12, hour=7), run("short", MON, 6, hour=19)], [w], [], P
    )
    rows = by_id(d)
    assert rows["long"].workout_id == w.workout_id
    # The shorter one is a Course libre, not a question about the day before.
    assert rows["short"].status is AttachmentStatus.UNPLANNED


def test_a_feeling_given_keeps_the_attachment() -> None:
    w = workout(MON)
    first = attach([run("short", MON, 6, hour=7)], [w], [], P)
    locked = [replace(a, locked=True) for a in first.attachments]
    d = attach([run("long", MON, 12, hour=19)], [w], locked, P)
    assert by_id(d)["long"].status is AttachmentStatus.UNPLANNED
    assert "short" not in by_id(d)


def test_a_run_at_23_30_counts_for_its_local_day() -> None:
    w = workout(MON)
    late = run("late", MON, 10, hour=23, minute=30)
    assert by_id(attach([late], [w], [], P))["late"].workout_id == w.workout_id


def test_a_run_without_any_possible_seance_is_a_course_libre() -> None:
    d = attach([run("a", MON, 10)], [workout(date(2027, 3, 5))], [], P)
    (a,) = d.attachments
    assert (a.status, a.workout_id) == (AttachmentStatus.UNPLANNED, None)
    assert d.done == []


def test_the_same_runs_twice_give_one_attachment() -> None:
    w = workout(MON)
    first = attach([run("a", MON, 10)], [w], [], P)
    again = attach([run("a", MON, 10)], [w], first.attachments, P)
    assert again.attachments == [] and again.done == []


def test_a_run_under_half_the_distance_is_only_proposed() -> None:
    w = workout(MON, km=12)
    (a,) = attach([run("a", MON, 5.9)], [w], [], P).attachments
    assert (a.status, a.reason) == (AttachmentStatus.PROPOSED, Reason.SHORT)


def test_the_day_before_comes_before_the_day_after() -> None:
    before = workout(date(2027, 2, 28))
    after = workout(date(2027, 3, 2))
    (a,) = attach([run("a", MON, 10)], [before, after], [], P).attachments
    assert (a.workout_id, a.status, a.reason) == (
        before.workout_id,
        AttachmentStatus.PROPOSED,
        Reason.DAY_BEFORE,
    )


def test_a_race_is_only_attached_on_its_day() -> None:
    race = workout(date(2027, 3, 2), km=21.1, kind="race")
    (a,) = attach([run("a", MON, 21)], [race], [], P).attachments
    assert a.status is AttachmentStatus.UNPLANNED


def test_a_cancelled_seance_takes_no_run() -> None:
    w = workout(MON, status=WorkoutStatus.CANCELLED)
    (a,) = attach([run("a", MON, 10)], [w], [], P).attachments
    assert a.status is AttachmentStatus.UNPLANNED
