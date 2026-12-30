"""Story 4.15: the launch gate only measures the jobs that gave their result."""

import sys
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import text
from support.fake_athletes import NOW

from running.adapters.persistence.athletes import SqlAthletes

sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))

import launch_check as gate  # noqa: E402

pytestmark = pytest.mark.integration

JOB = text(
    "insert into procrastinate_jobs (queue_name, task_name, args, status)"
    " values ('launch_test', :task, '{}', 'todo') returning id"
)
CALL = text(
    "insert into llm_call (athlete_id, usage, model, effort, attempt, input_tokens,"
    " output_tokens, cost_eur, duration_s, outcome, job_id, created_at)"
    " values (:a, 'plan', 'm', 'low', 1, 0, 0, 0, 1, :outcome, :job, now())"
)


def test_a_job_without_an_accepted_answer_is_a_failure(empty_app) -> None:
    athlete_id = SqlAthletes(empty_app).the_only_one(NOW)
    with empty_app.connect() as c:
        since = c.execute(text("select clock_timestamp()")).scalar_one()
    since -= timedelta(milliseconds=1)
    try:
        for task, outcomes in (
            ("running:generate_plan", ["GUARD", "ok"]),
            ("running:generate_plan", ["LLM_AUTH"]),
            ("running:generate_plan", ["GUARD", "LLM_TIMEOUT"]),
            ("running:feedback", ["LLM_ERROR"]),
            ("running:sync", []),
        ):
            with empty_app.begin() as c:
                job = c.execute(JOB, {"task": task}).scalar_one()
                for outcome in outcomes:
                    c.execute(CALL, {"a": athlete_id, "outcome": outcome, "job": job})
            for status in ("doing", "succeeded"):  # the triggers write the events
                with empty_app.begin() as c:
                    c.execute(
                        text(
                            "update procrastinate_jobs set status ="
                            " cast(:s as procrastinate_job_status) where id = :j"
                        ),
                        {"s": status, "j": job},
                    )
        found, failed = gate.durations(empty_app, since)
        assert {t: len(v) for t, v in found.items()} == {
            "running:feedback": 0,
            "running:generate_plan": 1,
            "running:sync": 1,
        }
        assert failed == {
            "running:feedback": 1,
            "running:generate_plan": 2,
            "running:sync": 0,
        }
    finally:
        with empty_app.begin() as c:
            c.execute(
                text("delete from procrastinate_jobs where queue_name = 'launch_test'")
            )
