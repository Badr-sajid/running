from datetime import date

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
    batch_statuses,
    run,
)

from running.application.history_import import (
    Reader,
    import_status,
    run_batch,
    start_import,
)
from running.application.ports.facts import BestEffort
from running.application.ports.source import SourceFailure
from running.domain.history import BatchStatus

RUNS = [run("i3", "2026-12-20"), run("i2", "2026-11-10"), run("i1", "2026-10-02")]


def setup(source: FakeSource | None = None):
    store, jobs, clock = FakeStore(), FakeJobs(), Clock()
    source = source or FakeSource(RUNS, date(2026, 10, 2))
    reader = Reader(source, FakeBronze(), FakeTransformer(), FakeFacts())
    return store, jobs, clock, reader


def test_the_import_is_planned_newest_first_and_its_first_batch_queued() -> None:
    store, jobs, clock, reader = setup()

    view = start_import(store, reader.source, jobs, clock, ATHLETE)

    assert (view.status, view.batches_total, view.batches_done) == ("running", 3, 0)
    assert jobs.batches == [0]


def test_each_batch_reads_only_and_queues_the_next_until_the_end() -> None:
    store, jobs, clock, reader = setup()
    start_import(store, reader.source, jobs, clock, ATHLETE)

    for seq in (0, 1, 2):
        run_batch(store, reader, jobs, clock, ATHLETE, seq)

    assert batch_statuses(store) == [BatchStatus.DONE] * 3
    assert jobs.batches == [0, 1, 2]
    assert reader.transformer.builds == 3
    ingested = [a["id"] for part in reader.bronze.appends for a in part["activities"]]
    assert ingested == ["i3", "i2", "i1"]  # newest first (FR-1)
    view = import_status(store, jobs, clock, ATHLETE)
    assert (view.status, view.ready) == ("done", True)


def test_a_failed_batch_shows_its_cause_and_retry_resumes_it() -> None:
    store, jobs, clock, reader = setup()
    start_import(store, reader.source, jobs, clock, ATHLETE)
    run_batch(store, reader, jobs, clock, ATHLETE, 0)
    reader.source.failure = SourceFailure.KEY_REFUSED

    run_batch(store, reader, jobs, clock, ATHLETE, 1)

    view = import_status(store, jobs, clock, ATHLETE)
    assert (view.status, view.error_code) == ("failed", "INTERVALS_KEY_REFUSED")
    assert batch_statuses(store)[:2] == [BatchStatus.DONE, BatchStatus.FAILED]

    reader.source.failure = None
    start_import(store, reader.source, jobs, clock, ATHLETE)  # « Réessayer »

    assert jobs.batches[-1] == 1  # the first batch not done
    run_batch(store, reader, jobs, clock, ATHLETE, 1)
    assert batch_statuses(store)[1] is BatchStatus.DONE


def test_a_batch_is_done_only_when_its_build_succeeded() -> None:
    store, jobs, clock, reader = setup()
    start_import(store, reader.source, jobs, clock, ATHLETE)
    reader.transformer.fail = True

    with pytest.raises(RuntimeError):
        run_batch(store, reader, jobs, clock, ATHLETE, 0)

    assert batch_statuses(store)[0] is BatchStatus.FAILED


def test_a_key_refused_at_start_plans_nothing() -> None:
    source = FakeSource(RUNS, date(2026, 10, 2))
    source.failure = SourceFailure.KEY_REFUSED
    store, jobs, clock, _ = setup(source)

    with pytest.raises(SourceFailure):
        start_import(store, source, jobs, clock, ATHLETE)

    assert import_status(store, jobs, clock, ATHLETE).status == "not_started"


def test_start_is_idempotent_while_a_batch_is_queued() -> None:
    store, jobs, clock, reader = setup()
    start_import(store, reader.source, jobs, clock, ATHLETE)
    jobs.running_batch = 0

    start_import(store, reader.source, jobs, clock, ATHLETE)

    assert jobs.batches == [0]


def test_history_ready_starts_the_first_threshold_estimate() -> None:
    store, jobs, clock, reader = setup()
    reader.facts.efforts = [
        BestEffort("i3", date(2026, 12, 20), 3000, 690, "gap"),
        BestEffort("i3", date(2026, 12, 20), 5000, 1200, "gap"),
    ]
    start_import(store, reader.source, jobs, clock, ATHLETE)

    for seq in (0, 1, 2):
        run_batch(store, reader, jobs, clock, ATHLETE, seq)

    [estimate] = store.memory.thresholds[ATHLETE]
    assert estimate.status.value == "estimated"
    assert estimate.origin.value == "initial"


def test_streams_are_read_only_within_the_stream_depth() -> None:
    old = run("i0", "2025-01-01")
    store, jobs, clock, reader = setup(FakeSource([*RUNS, old], date(2025, 1, 1)))
    start_import(store, reader.source, jobs, clock, ATHLETE)

    for seq in range(len(store.memory.history[ATHLETE].batches)):
        run_batch(store, reader, jobs, clock, ATHLETE, seq)

    assert "streams i3" in reader.source.calls
    assert "streams i0" not in reader.source.calls
