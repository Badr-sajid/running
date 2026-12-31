"""Story 4.15: the launch gate names what blocks."""

import sys
from datetime import UTC, date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))

import launch_check as gate  # noqa: E402

from running.domain.backup import BackupState, BackupView  # noqa: E402
from running.domain.parameters import Parameters  # noqa: E402

TODAY = date(2027, 1, 15)


def test_timings_need_measures_and_stay_under_target() -> None:
    assert not gate.timing("Feedback", [10, 12], 30).ok
    assert gate.timing("Feedback", [10, 12, 14, 25], 30).ok
    slow = gate.timing("Feedback", [10, 40, 45, 50], 30)
    assert not slow.ok and "cible 30 s" in slow.detail
    assert "7 échec(s)" in gate.timing("Plan", [109], 120, failed=7).detail


def test_the_failure_limits_are_those_of_nfr9() -> None:
    assert gate.failure_limits(Parameters()).ok
    assert not gate.failure_limits(Parameters(llm_feedback_cycle_s=120)).ok


def test_history_guards_turned_off_block_the_launch() -> None:
    assert gate.history_guards(Parameters()).ok
    off = gate.history_guards(Parameters(history_guards=False))
    assert not off.ok and "guards.py on" in off.detail
    assert not gate.history_guards(Parameters(comeback_rules=False)).ok


def test_a_recent_restore_is_required() -> None:
    assert not gate.restore(None, TODAY).ok
    assert gate.restore(date(2027, 1, 10), TODAY).ok
    assert not gate.restore(date(2026, 11, 1), TODAY).ok


def test_duckdb_decision_is_taken_by_end_of_february() -> None:
    assert gate.duckdb_decision(None, "1.5.6", TODAY).ok
    late = date(2027, 3, 2)
    assert not gate.duckdb_decision(None, "1.5.6", late).ok
    noted = gate.duckdb_decision("report:2027-04-30:dbt pas prêt", "1.5.6", late)
    assert noted.ok and "dbt pas prêt" in noted.detail
    assert not gate.duckdb_decision("report:2027-03-01:x", "1.5.6", late).ok
    assert not gate.duckdb_decision("report:2027-04-30:", "1.5.6", late).ok
    assert gate.duckdb_decision(None, "2.0.1", late).ok


def test_the_report_names_what_blocks() -> None:
    at = datetime(2027, 1, 15, 1, 30, tzinfo=UTC)
    checks = [
        gate.backup(BackupView(BackupState.OK, at, None)),
        gate.backup(BackupView(BackupState.FAILED, at, "UPLOAD_FAILED")),
        gate.ci(None),
    ]
    text, ok = gate.report(checks)
    assert not ok
    assert text.splitlines()[-1] == "Lancement en attente : Sauvegarde, CI verte."
    assert gate.report(checks[:1]) == (
        text.splitlines()[0] + "\nLancement autorisé.",
        True,
    )
