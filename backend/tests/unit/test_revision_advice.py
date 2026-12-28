"""Story 7.9: the advice to revise the Plan, once per episode (AD-30, FR18)."""

from dataclasses import replace
from datetime import timedelta
from uuid import UUID

from support.fake_athletes import ATHLETE_ID, NOW, FixedClock
from unit.test_api_attachment_answer import active
from unit.test_api_epic3 import TODAY

from running.application.ports.facts import RunDay
from running.application.revision_advice import review
from running.domain.plan import PlanStatus, WorkoutStatus
from running.domain.proposal import ProposalStatus


def plan_of(api):
    (plan,) = [
        p for _, p in api.store.memory.plans.values() if p.status is PlanStatus.ACTIVE
    ]
    return plan


def started_weeks_ago(api, days: int = 30) -> None:
    plan = plan_of(api)
    api.store.memory.plans[plan.id] = (
        ATHLETE_ID,
        replace(plan, activated_at=NOW - timedelta(days)),
    )


def ran_last(api, days_ago: int) -> None:
    api.facts.run_days = [RunDay(TODAY - timedelta(days_ago), 8000)]


def past(api, *statuses: WorkoutStatus) -> None:
    """The first Séances moved to the last days, with these statuses."""
    mine = sorted(
        (w for w in api.store.memory.workouts.values()),
        key=lambda w: w.day,
    )
    for n, (w, status) in enumerate(zip(mine, statuses, strict=False)):
        api.store.memory.workouts[w.id] = replace(
            w, day=TODAY - timedelta(len(statuses) - n), status=status
        )


def advice(api) -> list[dict]:
    review(api.store, api.facts, FixedClock(), ATHLETE_ID)
    return api.http.get("/pending-actions").json()["proposals"]


def test_14_days_without_a_run_opens_the_advice_with_its_figure() -> None:
    api = active()
    started_weeks_ago(api)
    ran_last(api, 15)
    (shown,) = advice(api)
    assert shown["kind"] == "plan_revision" and shown["auto_open"] is True
    assert shown["why"].startswith("15 jours sans Course")


def test_half_the_seances_missed_over_14_days() -> None:
    api = active()
    started_weeks_ago(api)
    ran_last(api, 1)
    M, D = WorkoutStatus.MISSED, WorkoutStatus.DONE
    past(api, M, D, M, D)
    (shown,) = advice(api)
    assert shown["why"] == "2 Séances manquées sur 4 prévues ces 14 derniers jours."


def test_three_seances_not_respected_in_a_row() -> None:
    api = active()
    started_weeks_ago(api)
    ran_last(api, 1)
    M, D = WorkoutStatus.MISSED, WorkoutStatus.DONE
    past(api, D, D, D, D, M, M, M)
    (shown,) = advice(api)
    assert shown["why"] == "3 Séances non respectées d'affilée."


def test_closed_it_does_not_come_back_in_the_episode_then_a_new_one_can() -> None:
    api = active()
    started_weeks_ago(api)
    ran_last(api, 15)
    (shown,) = advice(api)
    api.http.post(f"/proposals/{shown['id']}/refusal")
    assert advice(api) == []  # the same episode
    ran_last(api, 1)
    assert advice(api) == []  # back to normal: the episode ends
    ran_last(api, 15)
    (again,) = advice(api)
    assert again["id"] != shown["id"]


def test_facts_from_before_the_plan_give_no_advice() -> None:
    api = active()  # activated today
    ran_last(api, 20)
    assert advice(api) == []


def test_revoir_le_plan_starts_a_revision_and_answers_the_advice() -> None:
    api = active()
    started_weeks_ago(api)
    ran_last(api, 15)
    (shown,) = advice(api)
    started = api.http.post(f"/proposals/{shown['id']}/revision")
    assert started.status_code == 202, started.json()
    rev = api.store.memory.plans[UUID(started.json()["plan_id"])][1]
    assert rev.revises_id == plan_of(api).id
    stored = api.store.memory.proposals[UUID(shown["id"])][1]
    assert stored.status is ProposalStatus.CONFIRMED
