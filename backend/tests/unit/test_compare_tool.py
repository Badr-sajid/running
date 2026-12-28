"""Story 5.7: the comparison tool makes the app's Plan as on the old plan's start
day, with the app's own code, and writes nothing (synthetic data, AR30)."""

import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))

import compare_plan as compare  # noqa: E402
from support.llm import FakeLlm, good_plan, history  # noqa: E402
from unit.test_plan_generation import GOAL, INPUT, TODAY  # noqa: E402

from running.application.plan_generation import Generated  # noqa: E402

SPEC = {
    "start": TODAY.isoformat(),
    "goal": {
        "distance_m": GOAL.distance_m,
        "time_s": GOAL.time_s,
        "target_day": GOAL.target_day.isoformat(),
        "race": False,
        "max_sessions_per_week": 4,
    },
    "available_days": [1, 3, 5, 6],
    "long_run_day": 6,
    "threshold_s_per_km": 265,
    "hr_zones": [130, 145, 158, 170, 185],
}


def activity(day, metres: int, kind: str = "Run") -> dict:
    when = datetime(day.year, day.month, day.day, 18)
    return {"type": kind, "start_date_local": when.isoformat(), "distance": metres}


def activities(oldest, newest):
    assert newest == TODAY  # nothing is asked after the start day
    runs = [activity(r.day, r.distance_m) for r in history(TODAY)]
    return [
        *runs,
        activity(TODAY - timedelta(days=2), 40000, "Ride"),  # not a Course
        activity(TODAY + timedelta(days=1), 9000),  # after the start: ignored
    ]


def test_the_plan_is_made_as_on_the_start_day_by_the_app_code() -> None:
    llm = FakeLlm(good_plan(TODAY, GOAL.target_day))
    outcome, inp, costs = compare.run(SPEC, activities, llm)
    assert isinstance(outcome, Generated)
    assert inp.today == TODAY
    assert inp.done == tuple(sorted(history(TODAY), key=lambda r: r.day))
    assert inp.method == INPUT.method and inp.settings == INPUT.settings
    assert len(costs) == 1


def test_the_report_puts_the_grid_first_and_both_plans_side_by_side(
    tmp_path: Path,
) -> None:
    grid = tmp_path / "grille.md"
    grid.write_text("1. Volume max crédible\n2. Affûtage\n")
    outcome, inp, costs = compare.run(
        SPEC, activities, FakeLlm(good_plan(TODAY, GOAL.target_day))
    )
    text = compare.report(
        grid, "S1 : 4 sorties", outcome, inp, costs, datetime(2027, 4, 20)
    )
    assert text.index("## Grille") < text.index("## Plan de l'application")
    assert text.index("## Plan de l'application") < text.index("## Ancien plan")
    assert "1. Volume max crédible" in text and "S1 : 4 sorties" in text
    assert "Progression douce." in text and "| 1 | mar" in text
    assert "2027-04-20" in text  # dated


def test_nothing_is_read_or_written_inside_the_repository(tmp_path: Path) -> None:
    inside = compare.REPO / "rapport.md"
    done = subprocess.run(
        [
            sys.executable,
            str(compare.REPO / "backend" / "tools" / "compare_plan.py"),
            *("--spec", str(tmp_path / "s.json"), "--grid", str(tmp_path / "g.md")),
            *("--old", str(tmp_path / "o.md"), "--out", str(inside)),
        ],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 2 and not inside.exists()


def test_the_grid_is_written_before_anything_runs(tmp_path: Path) -> None:
    done = subprocess.run(
        [
            sys.executable,
            str(compare.REPO / "backend" / "tools" / "compare_plan.py"),
            *("--spec", str(tmp_path / "s.json"), "--grid", str(tmp_path / "g.md")),
            *("--old", str(tmp_path / "o.md"), "--out", str(tmp_path / "r.md")),
        ],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 2 and "grille" in done.stderr
