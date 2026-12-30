"""Story 4.13: the replay tool reads intervals.icu like gold does (synthetic data)."""

import runpy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))

import replay_feedback as replay  # noqa: E402

from running.domain.compliance import Status, evaluate  # noqa: E402
from running.domain.parameters import Parameters  # noqa: E402

ENTRY = {
    "activity": "i1",
    "day": "2026-10-04",
    "feeling": "normal",
    "kind": "interval",
    "name": "Fractionné 2 × 1 km",
    "blocks": [
        {
            "repeat": 2,
            "steps": [
                {"kind": "active", "distance_m": 1000, "pace": [240, 250]},
                {"kind": "recovery", "duration_s": 120, "hr": [0, 140]},
            ],
        }
    ],
}


def test_the_planned_seance_typed_again_is_judged_like_in_the_app() -> None:
    w = replay.workout(ENTRY)
    streams = {"time": list(range(730)), "heartrate": [150] * 730}
    intervals = [
        {
            "start_index": 0,
            "end_index": 245,
            "moving_time": 245,
            "distance": 1000,
            "average_heartrate": 170,
            "gap": 1000 / 245,
        },
        {
            "start_index": 245,
            "end_index": 365,
            "moving_time": 120,
            "distance": 300,
            "average_heartrate": 140,
            "gap": None,
        },
        {
            "start_index": 365,
            "end_index": 610,
            "moving_time": 245,
            "distance": 1000,
            "average_heartrate": 172,
            "gap": 1000 / 245,
        },
        {
            "start_index": 610,
            "end_index": 730,
            "moving_time": 120,
            "distance": 300,
            "average_heartrate": 140,
            "gap": None,
        },
    ]
    laps = replay.laps(intervals, streams)
    assert [len(lap.heartrate) for lap in laps] == [245, 120, 245, 120]
    c = evaluate(w.blocks, laps, Parameters())
    assert c.status is Status.EVALUATED and c.steps[0].measured == 245


def test_the_activity_reads_as_the_run_summary_of_gold() -> None:
    s = replay.summary(
        {
            "id": "i1",
            "start_date_local": "2026-10-04T08:00:00",
            "distance": 8000.4,
            "moving_time": 2700,
            "average_heartrate": 150,
            "gap": 1000 / 330,
            "gap_model": "strava",
        }
    )
    assert (s.distance_m, s.gap_s_per_km, s.average_hr) == (8000, 330, 150)


def test_the_report_and_plan_never_go_into_the_repository(
    tmp_path, monkeypatch
) -> None:
    plan = tmp_path / "plan.json"
    plan.write_text("[]")
    monkeypatch.setattr(
        sys, "argv", ["replay", "--plan", str(plan), "--out", str(replay.REPO / "r.md")]
    )
    assert replay.main() == 2


@pytest.mark.parametrize("tool", ["replay_feedback.py", "compare_plan.py"])
def test_in_the_image_a_mounted_folder_is_outside_the_repository(
    tool, tmp_path
) -> None:
    """The image holds /app/tools without .git: / must not pass for the repository."""
    source = Path(__file__).parents[2] / "tools" / tool
    copy = tmp_path / "app" / "tools" / tool
    copy.parent.mkdir(parents=True)
    copy.write_text(source.read_text())
    repo = runpy.run_path(str(copy))["REPO"]
    assert repo == (tmp_path / "app").resolve()
    assert not (tmp_path / "replay" / "report.md").resolve().is_relative_to(repo)
