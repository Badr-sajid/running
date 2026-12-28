"""SqlStore and ProcrastinateJobs against a real Postgres (see conftest.py)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from support.fake_athletes import NOW

from running.adapters.persistence.athletes import SqlAthletes
from running.adapters.persistence.store import SqlStore
from running.application.ports.store import SyncStatus
from running.bootstrap.jobs import jobs as procrastinate_jobs
from running.domain.history import BatchStatus, plan_batches
from running.domain.pace_threshold import Origin, ThresholdStatus, ThresholdVersion
from running.domain.parameters import Parameters
from running.domain.runner_profile import RunnerProfile, Unavailability

pytestmark = pytest.mark.integration


@pytest.fixture
def world(empty_app):
    athlete_id = SqlAthletes(empty_app).the_only_one(NOW)
    return SqlStore(empty_app), athlete_id, empty_app


def test_parameters_are_versioned_and_read_back(world) -> None:
    store, athlete_id, _ = world
    with store.transaction() as tx:
        assert tx.current_parameters(athlete_id) is None
        tx.add_parameters(athlete_id, 1, Parameters(), NOW)
        second = tx.add_parameters(athlete_id, 2, Parameters(trend_days=21), NOW)

    with store.transaction() as tx:
        assert tx.current_parameters(athlete_id) == (second, Parameters(trend_days=21))


def test_the_history_import_and_its_batches(world) -> None:
    store, athlete_id, _ = world
    batches = plan_batches(date(2026, 10, 1), date(2026, 12, 27), 30)
    with store.transaction() as tx:
        parameters = tx.add_parameters(athlete_id, 1, Parameters(), NOW)
        import_id = tx.create_history(
            athlete_id, NOW, date(2026, 10, 1), parameters, batches
        )
    with store.transaction() as tx:
        tx.set_batch(import_id, 1, BatchStatus.FAILED, "INTERVALS_QUOTA", NOW)

    with store.transaction() as tx:
        history = tx.history(athlete_id, for_update=True)
    assert history.batches == tuple(
        b
        if b.seq != 1
        else b.__class__(
            b.seq, b.oldest, b.newest, BatchStatus.FAILED, "INTERVALS_QUOTA"
        )
        for b in batches
    )
    assert (history.started_at, history.first_activity_on) == (NOW, date(2026, 10, 1))


def version(s_per_km: int, origin: Origin, status: ThresholdStatus) -> ThresholdVersion:
    import uuid

    return ThresholdVersion(
        uuid.uuid7(), s_per_km, origin, status, "raison", date(2026, 12, 27), None, None
    )


def test_threshold_versions_change_status_and_keep_their_reason(world) -> None:
    store, athlete_id, _ = world
    estimate = version(265, Origin.INITIAL, ThresholdStatus.ESTIMATED)
    with store.transaction() as tx:
        parameters = tx.add_parameters(athlete_id, 1, Parameters(), NOW)
        tx.add_threshold(athlete_id, estimate, parameters, NOW)
        tx.set_threshold_status(
            estimate.id, ThresholdStatus.CONFIRMED, date(2026, 12, 27), NOW
        )

    with store.transaction() as tx:
        [saved] = tx.thresholds(athlete_id)
    assert (saved.status, saved.effective_from, saved.confirmed_at, saved.reason) == (
        ThresholdStatus.CONFIRMED,
        date(2026, 12, 27),
        NOW,
        "raison",
    )


def test_the_database_refuses_a_confirmed_threshold_without_its_dates(world) -> None:
    store, athlete_id, _ = world
    with pytest.raises(IntegrityError), store.transaction() as tx:
        parameters = tx.add_parameters(athlete_id, 1, Parameters(), NOW)
        tx.add_threshold(
            athlete_id,
            version(265, Origin.MANUAL, ThresholdStatus.CONFIRMED),
            parameters,
            NOW,
        )


def test_the_profile_and_its_unavailabilities_are_replaced_on_save(world) -> None:
    store, athlete_id, _ = world
    profile = RunnerProfile(
        "Mollet",
        "",
        frozenset({"tue", "sun"}),
        "sun",
        (Unavailability(date(2027, 1, 10), date(2027, 1, 17), "Ski"),),
        "Europe/Paris",
        validated_at=NOW,
    )
    with store.transaction() as tx:
        tx.save_profile(athlete_id, profile, NOW)
        tx.save_profile(athlete_id, profile, NOW + timedelta(minutes=1))

    with store.transaction() as tx:
        saved = tx.profile(athlete_id)
    assert saved == profile
    assert saved.validated_at == NOW
    assert saved.nutrition is None


def test_sync_status_and_job_progress(world) -> None:
    store, athlete_id, engine = world
    with store.transaction() as tx:
        tx.save_sync_status(athlete_id, SyncStatus(False, "INTERVALS_QUOTA", None), NOW)
        tx.save_sync_status(athlete_id, SyncStatus(True, None, NOW), NOW)

    with store.transaction() as tx:
        assert tx.sync_status(athlete_id) == SyncStatus(True, None, NOW)


def test_a_sync_request_while_one_is_queued_gets_the_same_job(world) -> None:
    store, athlete_id, engine = world
    jobs = procrastinate_jobs(engine)
    try:
        first = jobs.request_sync(athlete_id)
        assert jobs.request_sync(athlete_id) == first
        assert jobs.active_sync(athlete_id) == first
        with store.transaction() as tx:
            tx.save_progress(
                first, athlete_id, "sync", 1, 2, "transformation", None, NOW
            )
        state = jobs.state(first)
        assert (state.kind, state.steps_done, state.step) == (
            "sync",
            1,
            "transformation",
        )
        assert state.status in ("queued", "running", "succeeded", "failed")
        assert jobs.state(first + 10_000) is None
    finally:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM procrastinate_jobs WHERE args ->> 'athlete_id' = :a"
                    " AND status <> 'doing'"
                ),
                {"a": str(athlete_id)},
            )


def test_backups_and_maintenances_are_kept_with_their_cause(world) -> None:
    from running.domain.backup import Chore, ChoreRun

    store, athlete_id, _ = world
    night = NOW - timedelta(days=1)
    with store.transaction() as tx:
        assert tx.last_chore(Chore.BACKUP) is None
        tx.record_chore(ChoreRun(Chore.BACKUP, night, night, True, None))
        tx.record_chore(ChoreRun(Chore.BACKUP, NOW, NOW, False, "UPLOAD_FAILED"))
        tx.record_chore(ChoreRun(Chore.MAINTENANCE, NOW, NOW, True, None))
    with store.transaction() as tx:
        assert tx.last_chore(Chore.BACKUP).cause == "UPLOAD_FAILED"
        assert tx.last_chore(Chore.BACKUP, ok=True).finished_at == night
        tx.erase_trial_state(athlete_id)
    with store.transaction() as tx:
        assert tx.last_chore(Chore.MAINTENANCE).ok
