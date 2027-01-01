"""Stories 3.5 to 3.16: the Objectif and the life of a Plan, with fakes (AR30)."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest
from support.fake_calendar import InMemoryCalendar
from support.fakes import ATHLETE, Clock, FakeFacts, FakeJobs, FakeStore
from support.llm import FakeLlm, good_plan, history, too_long_run

from running.application.ai_cost import ai_cost
from running.application.plans import (
    GoalInput,
    PlanError,
    abandon,
    accept,
    chrono_check,
    create_goal,
    plan_detail,
    plan_state,
    refuse,
    regenerate,
    request_generation,
    restart_lost_generation,
    run_generation,
    stop_plan,
)
from running.application.ports.calendar import CalendarRefused, CalendarUnavailable
from running.application.ports.facts import BestEffort, RunDay
from running.application.ports.llm import LlmUnavailable
from running.application.publication import (
    PublicationDisabled,
    mark_enabled,
    publish_pending,
    resync,
)
from running.application.runner_profile import validate_profile
from running.application.threshold import correct_threshold
from running.domain.plan import PlanStatus, WorkoutStatus
from running.domain.runner_profile import RunnerProfile

TODAY = date(2026, 12, 27)  # Sunday, in Paris at the fake clock's time
MONDAY = TODAY + timedelta(days=1)
TARGET = MONDAY + timedelta(days=34)
PROFILE = RunnerProfile(
    injuries_current="",
    injuries_past="tendinite d'Achille",
    available_days=frozenset({"tue", "thu", "sat", "sun"}),
    long_run_day="sun",
    unavailabilities=(),
    timezone="Europe/Paris",
)
GOAL = GoalInput(10000, 45 * 60, TARGET, 4, ("ne pas me blesser",))


class World:
    def __init__(self, validated: bool = True) -> None:
        self.store = FakeStore()
        self.clock = Clock()
        self.jobs = FakeJobs()
        self.facts = FakeFacts()
        self.facts.run_days = [RunDay(r.day, r.distance_m) for r in history(MONDAY)]
        self.facts.efforts = [
            BestEffort("i1", TODAY - timedelta(30), 10000, 2640, "real")
        ]
        if validated:
            validate_profile(self.store, self.clock, ATHLETE, PROFILE, 265)

    def goal(self, inp: GoalInput = GOAL):
        return create_goal(self.store, self.clock, ATHLETE, inp).goal

    def request(self, goal_id):
        return request_generation(
            self.store, self.facts, self.jobs, self.clock, ATHLETE, goal_id
        )

    def run(self, plan, *replies):
        llm = FakeLlm(*replies)
        out = run_generation(
            self.store, self.facts, llm, self.clock, ATHLETE, plan.id, plan.job_id
        )
        return out, llm

    def proposed(self):
        plan, _ = self.run(self.request(self.goal().id), good_plan(MONDAY, TARGET))
        assert plan.status is PlanStatus.PROPOSED, plan.error_message
        return plan

    def accept(self, plan, replace_active=False):
        return accept(
            self.store,
            self.facts,
            self.jobs,
            self.clock,
            ATHLETE,
            plan.id,
            replace_active,
        )

    @property
    def m(self):
        return self.store.memory


def test_a_goal_needs_a_validated_profile() -> None:
    world = World(validated=False)
    with pytest.raises(PlanError) as error:
        world.goal()
    assert error.value.code == "PROFILE_NOT_VALIDATED"


def test_a_target_less_than_four_weeks_away_gives_the_first_possible_day() -> None:
    world = World()
    with pytest.raises(PlanError) as error:
        world.goal(replace(GOAL, target_day=TODAY + timedelta(days=27)))
    assert error.value.code == "GOAL_TOO_SOON"
    assert error.value.detail["first_possible_day"] == TODAY + timedelta(weeks=4)
    assert world.goal(replace(GOAL, target_day=TODAY + timedelta(weeks=4)))


def test_days_changed_with_the_goal_change_the_profile() -> None:
    world = World()
    created = create_goal(
        world.store,
        world.clock,
        ATHLETE,
        replace(GOAL, available_days=frozenset({"tue", "sat", "sun"})),
    )
    assert created.profile_changed
    assert world.m.profiles[ATHLETE].available_days == {"tue", "sat", "sun"}
    assert not create_goal(world.store, world.clock, ATHLETE, GOAL).profile_changed


def test_a_plan_is_generated_step_by_step_and_proposed() -> None:
    world = World()
    plan = world.request(world.goal().id)
    assert plan.status is PlanStatus.GENERATING and world.jobs.generations == [plan.id]
    assert plan.goal_pace.low < 270 < plan.goal_pace.high  # 45:00 on 10 km

    proposed, llm = world.run(plan, good_plan(MONDAY, TARGET))

    assert proposed.status is PlanStatus.PROPOSED
    assert proposed.method == "daniels" and proposed.rationale
    prompt = llm.requests[0].prompt
    assert "tendinite d'Achille" in prompt and "ne pas me blesser" in prompt
    workouts = world.m.workouts.values()
    assert len(workouts) == 20 and all(w.blocks for w in workouts)
    assert world.m.progress[plan.job_id] == ("generate_plan", 3, 3, "guards", None)
    assert [c.outcome for _, c in world.m.llm_calls] == ["ok"]
    assert plan_state(world.store, ATHLETE).proposed == proposed
    assert world.m.outbox == []  # nothing published before acceptance


def test_three_guard_failures_name_the_guard_and_publish_nothing() -> None:
    world = World()
    plan = world.request(world.goal().id)
    bad = too_long_run(MONDAY, TARGET)
    failed, _ = world.run(plan, bad, bad, bad)

    assert failed.status is PlanStatus.FAILED
    assert failed.error_code == "GUARD_RUN_CAP"
    assert failed.error_message.startswith("Hausse d'une sortie : ")
    assert world.m.workouts == {} and world.m.outbox == []
    assert len(world.m.llm_calls) == 3  # every attempt is counted (story 3.17)
    assert plan_state(world.store, ATHLETE).failed == failed


def test_an_llm_outage_says_retry() -> None:
    world = World()
    plan = world.request(world.goal().id)
    failed, _ = world.run(plan, LlmUnavailable("LLM_QUOTA", "quota"))
    assert failed.error_code == "LLM_UNAVAILABLE"
    assert "ne répond pas" in failed.error_message


def test_a_stop_of_fourteen_days_starts_a_mode_reprise_not_a_refusal() -> None:
    world = World()
    goal = world.goal()
    world.facts.run_days = [RunDay(TODAY - timedelta(days=14), 8000)]
    plan = world.request(goal.id)  # story 7.6 (FR24): the refusal is gone
    assert plan.status is PlanStatus.GENERATING
    assert plan.recovery is not None
    assert plan.recovery.last_run_before == TODAY - timedelta(days=14)


def test_the_realistic_chrono_sets_the_race_pace_when_the_alert_is_on() -> None:
    world = World()
    plan = world.request(world.goal(replace(GOAL, time_s=36 * 60)).id)
    assert plan.realistic_time_s is not None and plan.realistic_time_s > 36 * 60
    assert plan.goal_pace.middle > 36 * 60 / 10


def test_a_refusal_keeps_the_instructions_and_a_failed_one_keeps_the_proposal() -> None:
    world = World()
    first = world.proposed()
    again = refuse(
        world.store, world.facts, world.jobs, world.clock, ATHLETE, first.id, "moins"
    )
    assert again.instructions == ("moins",) and again.version == 2
    failed, _ = world.run(again, LlmUnavailable("LLM_ERROR", "panne"))
    assert failed.status is PlanStatus.FAILED
    assert plan_state(world.store, ATHLETE).proposed == first

    # « Réessayer » keeps the Consigne; the next refusal adds to it.
    retry = regenerate(
        world.store, world.facts, world.jobs, world.clock, ATHLETE, failed.id
    )
    second, _ = world.run(retry, good_plan(MONDAY, TARGET))
    assert second.instructions == ("moins",)
    assert world.m.plans[first.id][1].status == "replaced"
    third = refuse(
        world.store, world.facts, world.jobs, world.clock, ATHLETE, second.id, "court"
    )
    assert third.instructions == ("moins", "court")
    new, llm = world.run(third, good_plan(MONDAY, TARGET))
    assert "moins" in llm.requests[0].prompt and "court" in llm.requests[0].prompt
    assert plan_state(world.store, ATHLETE).proposed == new


def test_an_empty_instruction_is_refused() -> None:
    world = World()
    plan = world.proposed()
    with pytest.raises(PlanError) as error:
        refuse(
            world.store, world.facts, world.jobs, world.clock, ATHLETE, plan.id, "  "
        )
    assert error.value.code == "INSTRUCTION_EMPTY"


def test_accepting_activates_once_and_queues_every_session() -> None:
    world = World()
    plan = world.proposed()
    active = world.accept(plan)
    assert active.status is PlanStatus.ACTIVE and active.activated_at
    assert active.pace_threshold_id == plan.pace_threshold_id
    assert len(world.m.outbox) == 20 and world.jobs.publications == 1
    with pytest.raises(PlanError) as error:
        world.accept(plan)
    assert error.value.code == "PLAN_NOT_PROPOSED"


def test_a_plan_whose_first_session_is_past_is_not_activated() -> None:
    world = World()
    plan = world.proposed()
    world.clock.instant += timedelta(days=2)
    world.facts.run_days.append(RunDay(TODAY + timedelta(days=1), 8000))
    detail = plan_detail(world.store, world.facts, world.clock, ATHLETE, plan.id)
    assert detail.stale is not None and detail.stale.code == "PAST_SESSION"
    with pytest.raises(PlanError) as error:
        world.accept(plan)
    assert error.value.code == "PLAN_STALE"
    assert world.m.outbox == [] and world.jobs.generations == [plan.id]


def test_a_new_plan_replaces_the_active_one_after_confirmation() -> None:
    world = World()
    old = world.accept(world.proposed())
    world.m.outbox.clear()
    new = world.proposed()
    with pytest.raises(PlanError) as error:
        world.accept(new)
    assert error.value.code == "ACTIVE_PLAN_CONFIRM"
    assert world.m.plans[old.id][1].status is PlanStatus.ACTIVE

    world.accept(new, replace_active=True)
    assert world.m.plans[old.id][1].status is PlanStatus.CANCELLED
    ops = [r["operation"] for r in world.m.outbox]
    assert ops.count("delete") == 20 and ops.count("upsert") == 20


def test_abandoning_a_proposal_leaves_the_active_plan() -> None:
    world = World()
    active = world.accept(world.proposed())
    proposal = world.proposed()
    abandon(world.store, world.clock, ATHLETE, proposal.id)
    state = plan_state(world.store, ATHLETE)
    assert state.active == active and state.proposed is None


def test_stopping_fetches_runs_first_and_removes_coming_sessions() -> None:
    world = World()
    active = world.accept(world.proposed())
    stopped = stop_plan(world.store, world.jobs, world.clock, ATHLETE, active.id)
    assert world.jobs.syncs == 1
    assert stopped.status is PlanStatus.CANCELLED
    assert all(w.status is WorkoutStatus.CANCELLED for w in world.m.workouts.values())
    assert plan_state(world.store, ATHLETE).stopped == stopped


def test_a_corrected_threshold_moves_paces_from_tomorrow_only() -> None:
    world = World()
    active = world.accept(world.proposed())
    world.m.outbox.clear()
    before = {w.id: w for w in world.m.workouts.values()}

    assert correct_threshold(world.store, world.clock, ATHLETE, 255)

    after = {w.id: w for w in world.m.workouts.values()}
    changed = [i for i in after if after[i].blocks != before[i].blocks]
    assert changed and all(after[i].day > TODAY for i in changed)
    for i in changed:
        for old, new in zip(before[i].blocks, after[i].blocks, strict=True):
            if getattr(old, "hr", None) is not None:
                assert old == new  # heart-rate targets do not move
    assert {r["workout_id"] for r in world.m.outbox} == set(changed)
    assert world.m.plans[active.id][1].status is PlanStatus.ACTIVE


def test_publication_sends_the_outbox_and_survives_an_outage() -> None:
    world = World()
    world.accept(world.proposed())
    calendar = InMemoryCalendar()

    assert (
        publish_pending(world.store, lambda: calendar, world.clock, ATHLETE, False) == 0
    )
    assert calendar.workouts == {}
    disabled = world.m.publication[ATHLETE]
    assert disabled.ok is None and disabled.code == "PUBLICATION_DISABLED"
    with pytest.raises(PublicationDisabled):
        resync(world.store, world.jobs, world.clock, ATHLETE)
    mark_enabled(world.store, world.clock, ATHLETE)

    class Down(InMemoryCalendar):
        def upsert(self, workout):
            raise CalendarUnavailable("down", "INTERVALS_QUOTA")

    publish_pending(world.store, Down, world.clock, ATHLETE, True)
    status = world.m.publication[ATHLETE]
    assert status.ok is False and status.code == "INTERVALS_QUOTA"

    sent = publish_pending(world.store, lambda: calendar, world.clock, ATHLETE, True)
    assert sent == 20 and len(calendar.workouts) == 20
    names = {w.name for w in calendar.workouts.values()}
    assert "Sortie longue 12 km" in names and "Seuil 17 min" in names
    status = world.m.publication[ATHLETE]
    assert status.ok and status.last_published_workout in calendar.workouts
    # Sent twice after a crash: still one event per Séance.
    for row in world.m.outbox:
        row["sent_at"] = None
    publish_pending(world.store, lambda: calendar, world.clock, ATHLETE, True)
    assert len(calendar.workouts) == 20


def test_a_seance_refused_by_the_calendar_lets_the_others_leave() -> None:
    world = World()
    world.accept(world.proposed())
    bad = world.m.outbox[0]["workout_id"]

    class Picky(InMemoryCalendar):
        def upsert(self, workout):
            if workout.id == bad:
                raise CalendarRefused("intervals.icu answered 422")
            super().upsert(workout)

    calendar = Picky()
    sent = publish_pending(world.store, lambda: calendar, world.clock, ATHLETE, True)
    assert sent == 19 and bad not in calendar.workouts
    assert [r["workout_id"] for r in world.m.outbox if not r["sent_at"]] == [bad]
    status = world.m.publication[ATHLETE]
    assert status.ok is False and status.code == "INTERVALS_REFUSED"


def test_a_seance_that_cannot_be_written_lets_the_others_leave() -> None:
    world = World()
    world.accept(world.proposed())
    bad = world.m.outbox[0]["workout_id"]
    world.m.workouts[bad] = replace(world.m.workouts[bad], blocks=())
    calendar = InMemoryCalendar()
    sent = publish_pending(world.store, lambda: calendar, world.clock, ATHLETE, True)
    assert sent == 19 and bad not in calendar.workouts
    status = world.m.publication[ATHLETE]
    assert status.ok is False and status.code == "WORKOUT_INVALID"


def test_an_active_plan_pins_the_corrected_threshold() -> None:
    world = World()
    active = world.accept(world.proposed())
    correct_threshold(world.store, world.clock, ATHLETE, 240)
    pinned = world.m.plans[active.id][1].pace_threshold_id
    newest = next(v for v in world.m.thresholds[ATHLETE] if v.id == pinned)
    assert newest.s_per_km == 240


def test_a_gap_effort_is_never_a_chrono() -> None:
    world = World()
    day = TODAY - timedelta(20)
    world.facts.efforts = [
        BestEffort("i1", day, 10000, 3000, "real"),
        BestEffort("i1", day, 10000, 2640, "gap"),
    ]
    found = chrono_check(
        world.store,
        world.facts,
        world.clock,
        ATHLETE,
        10000,
        2700,
        TODAY + timedelta(60),
    )
    assert found.record is not None and found.record.time_s == 3000


def test_a_new_plan_takes_the_place_of_the_seance_of_today_too() -> None:
    world = World()
    old = world.accept(world.proposed())
    workouts = [w for w in world.m.workouts.values() if w.plan_id == old.id]
    first = min(workouts, key=lambda w: w.day)
    world.m.workouts[first.id] = replace(first, day=TODAY)
    world.accept(world.proposed(), replace_active=True)
    assert world.m.workouts[first.id].status is WorkoutStatus.CANCELLED


def test_a_job_that_cannot_be_queued_fails_the_plan_which_can_be_retried() -> None:
    world = World()
    goal = world.goal()
    enqueue = world.jobs.enqueue_generation

    def down(athlete_id, plan_id):
        raise RuntimeError("database down")

    world.jobs.enqueue_generation = down
    with pytest.raises(RuntimeError):
        world.request(goal.id)
    failed = plan_state(world.store, ATHLETE).failed
    assert failed is not None and failed.error_code == "ERROR"

    world.jobs.enqueue_generation = enqueue
    again = regenerate(
        world.store, world.facts, world.jobs, world.clock, ATHLETE, failed.id
    )
    assert again.status is PlanStatus.GENERATING
    assert world.jobs.generations == [again.id]


def test_a_worker_faster_than_the_request_keeps_its_result() -> None:
    world = World()
    enqueue = world.jobs.enqueue_generation

    def at_once(athlete_id, plan_id):
        job_id = enqueue(athlete_id, plan_id)
        world.run(world.m.plans[plan_id][1], good_plan(MONDAY, TARGET))
        return job_id

    world.jobs.enqueue_generation = at_once
    assert world.request(world.goal().id).status is PlanStatus.PROPOSED


def test_a_generation_whose_job_was_lost_is_queued_again_after_a_minute() -> None:
    world = World()
    plan = world.request(world.goal().id)
    world.m.plans[plan.id] = (ATHLETE, replace(plan, job_id=None))
    world.jobs.generations.clear()

    def reopened() -> None:
        restart_lost_generation(world.store, world.jobs, world.clock, ATHLETE)

    reopened()
    assert world.jobs.generations == []  # the request may still be running
    world.clock.instant += timedelta(minutes=2)
    reopened()
    reopened()
    assert world.jobs.generations == [plan.id]


def test_generation_is_refused_before_the_profile_is_validated() -> None:
    world = World()
    goal = world.goal()
    world.m.profiles.clear()
    with pytest.raises(PlanError) as error:
        world.request(goal.id)
    assert error.value.code == "PROFILE_NOT_VALIDATED"


def test_a_running_generation_is_returned_rather_than_doubled() -> None:
    world = World()
    goal = world.goal()
    first = world.request(goal.id)
    assert world.request(goal.id) == first and len(world.jobs.generations) == 1


def test_clock_is_utc() -> None:
    assert Clock().now() == datetime(2026, 12, 27, 18, 0, tzinfo=UTC)


def test_the_month_cost_counts_failures_and_restarts_each_month() -> None:
    world = World()
    plan = world.request(world.goal().id)
    bad = too_long_run(MONDAY, TARGET)
    world.run(plan, bad, bad, bad)
    cost = ai_cost(world.store, world.clock, ATHLETE)
    assert cost.calls == 3 and cost.month_eur > 0 and cost.budget_eur == 10
    assert not cost.alert

    world.clock.instant = datetime(2027, 1, 1, 0, 30, tzinfo=UTC)  # 01:30 in Paris
    assert ai_cost(world.store, world.clock, ATHLETE).calls == 0
    assert len(world.m.llm_calls) == 3  # the history is kept


def test_above_eighty_percent_of_the_budget_warns() -> None:
    world = World()
    plan = world.request(world.goal().id)
    world.run(plan, *[too_long_run(MONDAY, TARGET)] * 3)
    for _ in range(30):
        world.run(world.request(plan.goal_id), *[too_long_run(MONDAY, TARGET)] * 3)
    assert ai_cost(world.store, world.clock, ATHLETE).alert


def test_an_unexpected_error_fails_the_plan_and_frees_the_next_generation() -> None:
    world = World()
    plan = world.request(world.goal().id)
    with pytest.raises(IndexError):
        world.run(plan)  # the fake LLM has no reply left
    assert world.m.plans[plan.id][1].status is PlanStatus.FAILED
    assert world.request(plan.goal_id).id != plan.id
