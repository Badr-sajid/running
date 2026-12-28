"""Story 4.14: nightly backup, its part on the Synchro screen, lake maintenance."""

import subprocess
from datetime import UTC, datetime, timedelta

import duckdb
import pytest
from support.fakes import Clock as FakeClock
from support.fakes import FakeStore

from running.adapters.backup.restic import Database, ResticBackup
from running.adapters.lake.maintenance import DuckLakeMaintenance
from running.application.backup import backup_status, run_backup, run_maintenance
from running.application.ports.backup import ChoreFailed
from running.domain.backup import BackupState, Chore, ChoreRun
from running.domain.parameters import Parameters

ENV = {"RESTIC_REPOSITORY": "s3:example/bucket", "RESTIC_PASSWORD": "pw"}
APP = Database("postgres", 5432, "app", "app_rw", "app-secret")
LAKE = Database("postgres", 5432, "lake", "lake_rw", "lake-secret")


class Recorder:
    def __init__(self, fail: str | None = None) -> None:
        self.calls: list[tuple[list[str], dict]] = []
        self.fail = fail

    def __call__(self, command, env):
        self.calls.append((list(command), dict(env)))
        code = 1 if self.fail and self.fail in " ".join(command) else 0
        return subprocess.CompletedProcess(command, code, "", "boom")


def backup(tmp_path, run, env=ENV) -> ResticBackup:
    return ResticBackup(APP, LAKE, "/data/lake/", 30, env, run, tmp_path / "staging")


def test_one_lot_a_night_state_catalog_and_files_then_30_days(tmp_path) -> None:
    run = Recorder()
    backup(tmp_path, run).run()
    commands = [c for c, _ in run.calls]
    assert [c[0] for c in commands] == ["pg_dump", "pg_dump", "restic", "restic"]
    assert "--dbname=app" in commands[0] and "--dbname=lake" in commands[1]
    assert commands[2][1] == "backup" and commands[2][-1] == "/data/lake/"
    assert str(tmp_path / "staging") in commands[2]
    assert commands[3][:2] == ["restic", "forget"]
    assert "--keep-within=30d" in commands[3] and "--prune" in commands[3]
    # each dump gets its own password, never on the command line
    assert run.calls[0][1]["PGPASSWORD"] == "app-secret"
    assert run.calls[1][1]["PGPASSWORD"] == "lake-secret"
    assert not any("secret" in " ".join(c) for c in commands)
    assert not (tmp_path / "staging").exists()


@pytest.mark.parametrize(
    ("fail", "code"),
    [
        ("pg_dump", "DUMP_FAILED"),
        ("backup", "UPLOAD_FAILED"),
        ("forget", "PRUNE_FAILED"),
    ],
)
def test_a_failed_step_names_its_cause(tmp_path, fail, code) -> None:
    with pytest.raises(ChoreFailed) as failed:
        backup(tmp_path, Recorder(fail)).run()
    assert failed.value.code == code
    assert not (tmp_path / "staging").exists()


def test_without_repository_nor_password_nothing_runs(tmp_path) -> None:
    run = Recorder()
    with pytest.raises(ChoreFailed) as failed:
        backup(tmp_path, run, {"RESTIC_REPOSITORY": "x"}).run()
    assert failed.value.code == "NOT_CONFIGURED" and run.calls == []


class Failing:
    def run(self) -> None:
        raise ChoreFailed("UPLOAD_FAILED")


class Working:
    def run(self) -> None:
        pass


def test_the_synchro_screen_shows_the_cause_of_a_failed_backup() -> None:
    store, clock = FakeStore(), FakeClock()
    p = Parameters()
    assert backup_status(store, clock, p).state is BackupState.NONE
    run_backup(store, Working(), clock)
    ok = backup_status(store, clock, p)
    assert (ok.state, ok.last_success_at) == (BackupState.OK, clock.instant)
    clock.instant += timedelta(days=1)
    run_backup(store, Failing(), clock)
    failed = backup_status(store, clock, p)
    assert (failed.state, failed.cause) == (BackupState.FAILED, "UPLOAD_FAILED")
    assert failed.last_success_at == clock.instant - timedelta(days=1)


def test_a_missed_night_shows_too() -> None:
    store, clock = FakeStore(), FakeClock()
    run_backup(store, Working(), clock)
    clock.instant += timedelta(hours=Parameters().backup_max_age_h + 1)
    view = backup_status(store, clock, Parameters())
    assert (view.state, view.cause) == (BackupState.FAILED, "STALE")


def test_a_run_has_a_cause_exactly_when_it_failed() -> None:
    at = datetime(2026, 12, 29, tzinfo=UTC)
    with pytest.raises(ValueError):
        ChoreRun(Chore.BACKUP, at, at, True, "X")


def lake(tmp_path):
    def open_writer():
        c = duckdb.connect()
        c.execute("LOAD ducklake")
        c.execute(
            f"ATTACH 'ducklake:{tmp_path}/cat.ducklake' AS lake"
            f" (DATA_PATH '{tmp_path}/data/')"
        )
        return c

    return open_writer


def test_the_weekly_maintenance_keeps_the_data(tmp_path) -> None:
    open_writer = lake(tmp_path)
    c = open_writer()
    c.execute("create table lake.t(a int)")
    for i in range(5):
        c.execute(f"insert into lake.t values ({i})")
    c.close()
    store, clock = FakeStore(), FakeClock()
    run = run_maintenance(store, DuckLakeMaintenance(open_writer, 7), clock)
    assert run.ok
    c = open_writer()
    assert c.execute("select count(*) from lake.t").fetchone() == (5,)


def test_a_failed_maintenance_is_recorded(tmp_path) -> None:
    def broken():
        raise duckdb.IOException("no lake")

    store = FakeStore()
    run = run_maintenance(store, DuckLakeMaintenance(broken, 7), FakeClock())
    assert (run.ok, run.cause) == (False, "MAINTENANCE_FAILED")
