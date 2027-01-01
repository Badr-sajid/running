from datetime import UTC, date, datetime

import pytest
from support.fakes import (
    ATHLETE,
    Clock,
    FakeBronze,
    FakeFacts,
    FakeJobs,
    FakeSource,
    FakeStore,
    FakeTransformer,
    run,
)

from running.application.history_import import Reader, run_batch, start_import
from running.application.ports.source import SourceFailure
from running.application.ports.store import SyncStatus
from running.application.sync import daily_sync_due, run_sync
from running.domain.runner_profile import RunnerProfile


def imported() -> tuple[FakeStore, FakeJobs, Clock, Reader]:
    store, jobs, clock = FakeStore(), FakeJobs(), Clock()
    source = FakeSource(
        [run("i2", "2026-12-26"), run("i1", "2026-12-20")], date(2026, 12, 20)
    )
    reader = Reader(source, FakeBronze(), FakeTransformer(), FakeFacts())
    start_import(store, source, jobs, clock, ATHLETE)
    run_batch(store, reader, jobs, clock, ATHLETE, 0)
    return store, jobs, clock, reader


def test_a_sync_takes_the_new_runs_and_marks_the_deleted_ones() -> None:
    store, jobs, clock, reader = imported()
    reader.source.listed.insert(0, run("i3", "2026-12-27"))
    reader.source.listed.remove(
        next(a for a in reader.source.listed if a["id"] == "i2")
    )
    reader.facts.known = {"i1": date(2026, 12, 20), "i2": date(2026, 12, 26)}

    run_sync(store, reader, jobs, clock, ATHLETE, 7)

    appended = reader.bronze.appends[-1]
    # From a week before the import start: older runs are the batches' part.
    assert [a["id"] for a in appended["activities"]] == ["i3", "i1"]
    assert appended["absent_activity_ids"] == ["i2"]
    assert store.memory.sync[ATHLETE].reception_ok is True
    assert store.memory.progress[7] == ("sync", 3, 3, None, None)


def test_a_sync_takes_runs_only() -> None:
    store, jobs, clock, reader = imported()
    ride = {**run("r1", "2026-12-27"), "type": "VirtualRide", "distance": None}
    reader.source.listed.insert(0, ride)

    run_sync(store, reader, jobs, clock, ATHLETE, 7)

    appended = reader.bronze.appends[-1]
    assert "r1" not in [a["id"] for a in appended["activities"]]
    assert "streams r1" not in reader.source.calls


def test_a_failed_sync_keeps_its_progress_and_says_why() -> None:
    store, jobs, clock, reader = imported()
    builds = reader.transformer.builds
    reader.source.failure = SourceFailure.QUOTA

    run_sync(store, reader, jobs, clock, ATHLETE, 8)

    status = store.memory.sync[ATHLETE]
    assert (status.reception_ok, status.reception_code) == (False, "INTERVALS_QUOTA")
    assert store.memory.progress[8] == ("sync", 0, 3, "ingestion", "INTERVALS_QUOTA")
    assert reader.transformer.builds == builds


def test_a_failed_transformation_is_said_and_keeps_the_last_success() -> None:
    store, jobs, clock, reader = imported()
    run_sync(store, reader, jobs, clock, ATHLETE, 8)
    last = store.memory.sync[ATHLETE].last_sync_at
    clock.instant = datetime(2026, 12, 28, 4, 0, tzinfo=UTC)
    reader.transformer.fail = True

    with pytest.raises(RuntimeError):
        run_sync(store, reader, jobs, clock, ATHLETE, 9)

    status = store.memory.sync[ATHLETE]
    assert (status.reception_ok, status.reception_code) == (False, "SYNC_FAILED")
    assert status.last_sync_at == last


def test_the_daily_sync_is_due_at_three_local_time() -> None:
    store = FakeStore()
    store.memory.profiles[ATHLETE] = RunnerProfile(
        "", "", frozenset({"sun"}), "sun", (), "Europe/Paris"
    )

    assert daily_sync_due(
        store, Clock(datetime(2026, 12, 27, 2, 15, tzinfo=UTC)), ATHLETE
    )
    assert not daily_sync_due(
        store, Clock(datetime(2026, 12, 27, 1, 45, tzinfo=UTC)), ATHLETE
    )


def test_a_daily_sync_missed_at_three_is_caught_up_once() -> None:
    store = FakeStore()
    store.memory.profiles[ATHLETE] = RunnerProfile(
        "", "", frozenset({"sun"}), "sun", (), "Europe/Paris"
    )
    later = Clock(datetime(2026, 12, 27, 7, 15, tzinfo=UTC))
    evening = datetime(2026, 12, 26, 20, 0, tzinfo=UTC)
    store.memory.sync[ATHLETE] = SyncStatus(False, "INTERVALS_UNAVAILABLE", evening)
    assert daily_sync_due(store, later, ATHLETE)  # the server was down at 03:00
    done = datetime(2026, 12, 27, 2, 5, tzinfo=UTC)  # 03:05 in Paris
    store.memory.sync[ATHLETE] = SyncStatus(True, None, done)
    assert not daily_sync_due(store, later, ATHLETE)


def test_the_window_starts_a_week_before_the_last_successful_sync() -> None:
    store, jobs, clock, reader = imported()
    run_sync(store, reader, jobs, clock, ATHLETE, 1)
    clock.instant = datetime(2027, 6, 30, 4, 0, tzinfo=UTC)
    run_sync(store, reader, jobs, clock, ATHLETE, 2)
    reader.source.calls.clear()
    clock.instant = datetime(2027, 7, 1, 4, 0, tzinfo=UTC)
    reader.source.failure = SourceFailure.UNAVAILABLE

    run_sync(store, reader, jobs, clock, ATHLETE, 3)
    assert store.memory.sync[ATHLETE].last_sync_at == datetime(
        2027, 6, 30, 4, 0, tzinfo=UTC
    )
    reader.source.failure = None
    run_sync(store, reader, jobs, clock, ATHLETE, 4)

    assert reader.source.calls[0] == "activities 2027-06-23 2027-07-01"


def test_before_the_import_a_sync_reports_nothing() -> None:
    store, jobs, clock = FakeStore(), FakeJobs(), Clock()
    reader = Reader(FakeSource(), FakeBronze(), FakeTransformer(), FakeFacts())

    run_sync(store, reader, jobs, clock, ATHLETE, 9)

    assert store.memory.sync == {}
    assert store.memory.progress[9] == ("sync", 3, 3, None, None)
    assert reader.bronze.appends == [] and reader.transformer.builds == 0
