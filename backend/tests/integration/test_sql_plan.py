"""The Objectif, the Plan, its Séances and Blocs, the outbox and the LLM calls."""

import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from support.fake_athletes import NOW

from running.adapters.persistence.athletes import SqlAthletes
from running.adapters.persistence.store import SqlStore
from running.bootstrap.jobs import jobs as procrastinate_jobs
from running.domain.attachment import Attachment, AttachmentStatus, Reason
from running.domain.compliance import (
    Basis,
    Compliance,
    StepResult,
    StoredCompliance,
    Verdict,
    unplanned,
)
from running.domain.compliance import Status as ComplianceStatus
from running.domain.feedback import Feedback, FeedbackStatus, FeedbackText
from running.domain.feeling import Feeling, GivenFeeling
from running.domain.hr_zones import to_five
from running.domain.intensity import IntensityRef, PaceBand, goal_pace
from running.domain.pace_threshold import Origin, ThresholdStatus, ThresholdVersion
from running.domain.parameters import Parameters
from running.domain.plan import (
    GoalRecord,
    LlmCallRecord,
    PlanRecord,
    PlanStatus,
    PublicationStatus,
    StoredWorkout,
    WorkoutStatus,
)
from running.domain.plan_generation import Goal
from running.domain.recovery import Marks
from running.domain.session import (
    SessionType,
    Settings,
    Volume,
    VolumeUnit,
    build,
    planned_distance_m,
    planned_duration_s,
)

pytestmark = pytest.mark.integration
P = Parameters()
SETTINGS = Settings(
    265, P, to_five((130, 145, 158, 170, 185)), goal_pace(12600, 42195, P)
)


@pytest.fixture
def world(empty_app):
    athlete_id = SqlAthletes(empty_app).the_only_one(NOW)
    store = SqlStore(empty_app)
    threshold = ThresholdVersion(
        uuid.uuid7(),
        265,
        Origin.INITIAL,
        ThresholdStatus.CONFIRMED,
        "raison",
        date(2026, 12, 27),
        date(2026, 12, 27),
        NOW,
    )
    with store.transaction() as tx:
        parameters = tx.add_parameters(athlete_id, 1, P, NOW)
        tx.add_threshold(athlete_id, threshold, parameters, NOW)
        goal = GoalRecord(
            uuid.uuid7(),
            Goal(42195, 12600, date(2027, 4, 11), 4, ("finir",), True),
            NOW,
        )
        tx.add_goal(athlete_id, goal)
    return store, athlete_id, goal, threshold.id, parameters


def plan(goal, threshold_id, parameters, status=PlanStatus.GENERATING, at=NOW):
    return PlanRecord(
        id=uuid.uuid7(),
        goal_id=goal.id,
        status=status,
        version=1,
        pace_threshold_id=threshold_id,
        parameter_set_id=parameters,
        goal_pace=PaceBand(296.0, 302.0),
        hr_zones=(130, 145, 158, 170, 185),
        created_at=at,
    )


def workout(plan_id, day, kind, volume, ref) -> StoredWorkout:
    blocks = build(kind, volume, ref, SETTINGS)
    return StoredWorkout(
        id=uuid.uuid7(),
        plan_id=plan_id,
        day=day,
        kind=kind,
        ref=ref,
        volume=volume,
        purpose="but",
        justification="pourquoi",
        distance_m=planned_distance_m(blocks, SETTINGS),
        duration_s=planned_duration_s(blocks, SETTINGS),
        status=WorkoutStatus.PLANNED,
        blocks=blocks,
        snapshot={"name": "séance"},
    )


def test_a_goal_is_read_back(world) -> None:
    store, athlete_id, goal, _, _ = world
    with store.transaction() as tx:
        assert tx.goal(goal.id) == goal
        assert tx.latest_goal(athlete_id) == goal


def test_a_plan_moves_through_its_states(world) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    generating = plan(goal, threshold_id, parameters)
    with store.transaction() as tx:
        tx.add_plan(athlete_id, generating)
    proposed = replace(
        generating,
        status=PlanStatus.PROPOSED,
        method="daniels",
        rationale="un Plan",
        instructions=("moins de seuil",),
        step="verify",
        proposed_at=NOW,
    )
    with store.transaction() as tx:
        tx.save_plan(proposed)
    with store.transaction() as tx:
        assert tx.plan(generating.id, for_update=True) == proposed
        assert tx.plans(athlete_id, frozenset({PlanStatus.PROPOSED})) == [proposed]
        assert tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE})) == []


def test_a_revision_in_mode_reprise_is_read_back(world) -> None:
    """Stories 7.3 to 7.6: the revised Plan, its digest and the frozen marks."""
    store, athlete_id, goal, threshold_id, parameters = world
    current = replace(plan(goal, threshold_id, parameters), status=PlanStatus.ACTIVE)
    marks = Marks(
        date(2027, 1, 4), date(2026, 12, 10), date(2026, 11, 30), 40000, 14000
    )
    revision = replace(
        plan(goal, threshold_id, parameters),
        revises_id=current.id,
        revises_digest="abc",
        recovery=marks,
    )
    with store.transaction() as tx:
        tx.add_plan(athlete_id, current)
        tx.add_plan(athlete_id, revision)
    with store.transaction() as tx:
        assert tx.plan(revision.id) == revision
        tx.save_plan(replace(current, status=PlanStatus.SUSPENDED))
    with store.transaction() as tx:
        assert tx.plans(athlete_id, frozenset({PlanStatus.SUSPENDED})) == [
            replace(current, status=PlanStatus.SUSPENDED)
        ]


def test_only_one_proposed_plan_at_a_time(world) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    with store.transaction() as tx:
        tx.add_plan(
            athlete_id, plan(goal, threshold_id, parameters, PlanStatus.PROPOSED)
        )
    with pytest.raises(IntegrityError), store.transaction() as tx:
        tx.add_plan(
            athlete_id,
            plan(
                goal, threshold_id, parameters, PlanStatus.PROPOSED, NOW + timedelta(1)
            ),
        )


@pytest.mark.parametrize(
    ("kind", "volume", "ref"),
    [
        (SessionType.EASY, Volume(10000, VolumeUnit.METRES), IntensityRef.Z2),
        (SessionType.INTERVAL, Volume(5000, VolumeUnit.METRES), IntensityRef.I),
        (SessionType.RACE_PACE, Volume(1800, VolumeUnit.SECONDS), IntensityRef.GOAL),
    ],
)
def test_a_workout_keeps_its_blocks(world, kind, volume, ref) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    p = plan(goal, threshold_id, parameters)
    w = workout(p.id, date(2027, 1, 5), kind, volume, ref)
    with store.transaction() as tx:
        tx.add_plan(athlete_id, p)
        tx.save_workouts(p.id, [w])
    with store.transaction() as tx:
        assert tx.workouts(p.id) == [w]
        assert tx.workout(w.id) == w

    cancelled = replace(w, status=WorkoutStatus.CANCELLED)
    with store.transaction() as tx:
        tx.save_workouts(p.id, [cancelled])
    with store.transaction() as tx:
        assert tx.workout(w.id) == cancelled


def test_the_outbox_and_the_publication_status(world) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    p = plan(goal, threshold_id, parameters)
    w = workout(
        p.id,
        date(2027, 1, 5),
        SessionType.EASY,
        Volume(8000, VolumeUnit.METRES),
        IntensityRef.Z2,
    )
    with store.transaction() as tx:
        tx.add_plan(athlete_id, p)
        tx.save_workouts(p.id, [w])
        tx.enqueue_publication(athlete_id, w.id, "upsert", NOW)
        assert tx.publication_status(athlete_id) == PublicationStatus(
            None, None, None, None
        )
    with store.transaction() as tx:
        (pending,) = tx.pending_publications(athlete_id, 10)
        tx.publication_failed(pending.id, "INTERVALS_UNREACHABLE")
    with store.transaction() as tx:
        (pending,) = tx.pending_publications(athlete_id, 10)
        assert pending.attempts == 1
        tx.publication_done(pending.id, NOW)
        status = PublicationStatus(True, None, NOW, w.id)
        tx.save_publication_status(athlete_id, status, NOW)
    with store.transaction() as tx:
        assert tx.pending_publications(athlete_id, 10) == []
        assert tx.publication_status(athlete_id) == status


def test_llm_calls_are_kept(world) -> None:
    store, athlete_id, _, _, _ = world
    call = LlmCallRecord(
        "plan",
        "claude-opus-5-5",
        "medium",
        1,
        9000,
        6000,
        0.1404,
        61.5,
        "ok",
        None,
        NOW,
    )
    with store.transaction() as tx:
        tx.add_llm_call(athlete_id, call)
    with store.transaction() as tx:
        assert tx.llm_calls_since(athlete_id, NOW - timedelta(days=1)) == [call]
        assert (
            tx.llm_calls_since(athlete_id, datetime.max.replace(tzinfo=NOW.tzinfo))
            == []
        )


def test_a_publication_state_before_any_sync_leaves_reception_unknown(world) -> None:
    store, athlete_id, _, _, _ = world
    with store.transaction() as tx:
        tx.save_publication_status(
            athlete_id, PublicationStatus(None, "PUBLICATION_DISABLED", None, None), NOW
        )
    with store.transaction() as tx:
        assert tx.sync_status(athlete_id) is None
        assert tx.publication_status(athlete_id).code == "PUBLICATION_DISABLED"


def test_generation_and_publication_jobs_are_queued(world, empty_app) -> None:
    _, athlete_id, _, _, _ = world
    jobs = procrastinate_jobs(empty_app)
    try:
        plan_id = uuid.uuid7()
        job = jobs.enqueue_generation(athlete_id, plan_id)
        assert jobs.state(job).kind == "generate_plan"
        first = jobs.request_publication(athlete_id)
        assert jobs.state(first).kind == "publish"
        second = jobs.request_publication(athlete_id)
        # One queued at a time. In CI the stack's worker may take the first job
        # between the two calls: a running job does not hold the queueing lock,
        # so a new one is queued to send the rows written since.
        if second != first:
            assert jobs.state(first).status != "queued"
            assert jobs.state(second).kind == "publish"
    finally:
        with empty_app.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM procrastinate_jobs WHERE args ->> 'athlete_id' = :a"
                    " AND status <> 'doing'"
                ),
                {"a": str(athlete_id)},
            )


def _attached(rid, w, status, metres=10000, hour=18):
    day = w.day
    return Attachment(
        rid,
        datetime(day.year, day.month, day.day, hour, 0),
        day,
        metres,
        None if status is AttachmentStatus.UNPLANNED else w.id,
        status,
        None if status is AttachmentStatus.UNPLANNED else Reason.SAME_DAY,
    )


def test_a_longer_run_takes_the_seance_in_one_transaction(world) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    p = plan(goal, threshold_id, parameters, PlanStatus.ACTIVE)
    w = workout(
        p.id,
        date(2027, 1, 5),
        SessionType.EASY,
        Volume(10000, VolumeUnit.METRES),
        IntensityRef.Z2,
    )
    with store.transaction() as tx:
        tx.add_plan(athlete_id, p)
        tx.save_workouts(p.id, [w])
        tx.save_attachments(
            athlete_id,
            [_attached("short", w, AttachmentStatus.CONFIRMED, 6000, 7)],
            NOW,
        )
        tx.set_workout_status(w.id, WorkoutStatus.DONE)
    freed = _attached("short", w, AttachmentStatus.UNPLANNED, 6000, 7)
    longer = _attached("long", w, AttachmentStatus.CONFIRMED, 12000)
    with store.transaction() as tx:  # the freed holder first: the index holds
        tx.save_attachments(athlete_id, [freed, longer], NOW)
    with store.transaction() as tx:
        assert tx.attachments(athlete_id) == [freed, longer]
        assert tx.workout(w.id).status is WorkoutStatus.DONE
    with pytest.raises(IntegrityError), store.transaction() as tx:
        tx.save_attachments(
            athlete_id, [_attached("third", w, AttachmentStatus.CONFIRMED)], NOW
        )


def test_the_trial_reset_keeps_history_costs_and_parameters(world) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    p = plan(goal, threshold_id, parameters, PlanStatus.ACTIVE)
    w = workout(
        p.id,
        date(2027, 1, 5),
        SessionType.EASY,
        Volume(10000, VolumeUnit.METRES),
        IntensityRef.Z2,
    )
    call = LlmCallRecord(
        "plan", "claude-opus-5-5", "medium", 1, 10, 20, 0.1, 3.0, "ok", None, NOW
    )
    with store.transaction() as tx:
        tx.add_plan(athlete_id, p)
        tx.save_workouts(p.id, [w])
        tx.enqueue_publication(athlete_id, w.id, "upsert", NOW)
        tx.save_attachments(
            athlete_id, [_attached("a", w, AttachmentStatus.CONFIRMED)], NOW
        )
        tx.add_llm_call(athlete_id, call)
        tx.save_review(athlete_id, p.id, {"done_m": 10000}, NOW)
        tx.save_review(athlete_id, p.id, {"done_m": 1}, NOW)  # frozen once
        assert tx.review(p.id) == {"done_m": 10000}
        tx.erase_trial_state(athlete_id)
    with store.transaction() as tx:
        assert tx.review(p.id) is None
        assert tx.attachments(athlete_id) == []
        assert tx.plans(athlete_id, frozenset(PlanStatus)) == []
        assert tx.latest_goal(athlete_id) is None
        assert tx.thresholds(athlete_id) == []
        assert tx.profile(athlete_id) is None
        assert tx.pending_publications(athlete_id, 10) == []
        assert len(tx.llm_calls_since(athlete_id, NOW - timedelta(days=1))) == 1
        assert tx.parameters(parameters) == P


def test_a_feeling_is_written_once_and_locks_its_attachment(world) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    p = plan(goal, threshold_id, parameters, PlanStatus.ACTIVE)
    w = workout(
        p.id,
        date(2027, 1, 5),
        SessionType.EASY,
        Volume(10000, VolumeUnit.METRES),
        IntensityRef.Z2,
    )
    first = GivenFeeling("a", Feeling.HARD, NOW)
    with store.transaction() as tx:
        tx.add_plan(athlete_id, p)
        tx.save_workouts(p.id, [w])
        tx.save_attachments(
            athlete_id, [_attached("a", w, AttachmentStatus.CONFIRMED)], NOW
        )
        tx.add_feeling(athlete_id, first)
        tx.add_feeling(athlete_id, GivenFeeling("a", Feeling.EASY, NOW))  # ignored
    with store.transaction() as tx:
        assert tx.feeling(athlete_id, "a") == first
        assert tx.feeling(athlete_id, "b") is None
        (a,) = tx.attachments(athlete_id)
        assert a.locked
        tx.erase_trial_state(athlete_id)  # the feeling goes before its attachment
    with store.transaction() as tx:
        assert tx.feeling(athlete_id, "a") is None


def test_a_conformite_is_kept_and_replaced_for_its_run(world) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    p = plan(goal, threshold_id, parameters, PlanStatus.ACTIVE)
    w = workout(
        p.id,
        date(2027, 1, 5),
        SessionType.EASY,
        Volume(10000, VolumeUnit.METRES),
        IntensityRef.Z2,
    )
    judged = StoredCompliance(
        "a",
        w.id,
        Compliance(
            ComplianceStatus.EVALUATED,
            None,
            (StepResult(0, Verdict.RESPECTED, Basis.HR, 91, 130, 145),),
            100,
            True,
            False,
        ),
    )
    with store.transaction() as tx:
        tx.add_plan(athlete_id, p)
        tx.save_workouts(p.id, [w])
        tx.save_attachments(
            athlete_id, [_attached("a", w, AttachmentStatus.CONFIRMED)], NOW
        )
        tx.save_compliance(
            athlete_id, replace(judged, result=unplanned()), parameters, NOW
        )
        tx.save_compliance(athlete_id, judged, parameters, NOW)  # replaced
    with store.transaction() as tx:
        assert tx.compliances(athlete_id) == [judged]
        tx.erase_trial_state(athlete_id)
    with store.transaction() as tx:
        assert tx.compliances(athlete_id) == []


def test_a_feedback_is_kept_with_its_texts_once_ready(world) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    p = plan(goal, threshold_id, parameters, PlanStatus.ACTIVE)
    w = workout(
        p.id,
        date(2027, 1, 5),
        SessionType.EASY,
        Volume(10000, VolumeUnit.METRES),
        IntensityRef.Z2,
    )
    waiting = Feedback("a", FeedbackStatus.GENERATING, None, None, 0, 701, NOW)
    ready = replace(
        waiting,
        status=FeedbackStatus.READY,
        text=FeedbackText("Fort 150 bpm.", "Plus doux.", "Suite."),
        relaunch_count=1,
        parameter_set_id=parameters,
    )
    with store.transaction() as tx:
        tx.add_plan(athlete_id, p)
        tx.save_workouts(p.id, [w])
        tx.save_attachments(
            athlete_id, [_attached("a", w, AttachmentStatus.CONFIRMED)], NOW
        )
        tx.save_feedback(athlete_id, waiting)
        assert tx.feedback(athlete_id, "a") == waiting
        tx.save_feedback(athlete_id, ready)
    with store.transaction() as tx:
        assert tx.feedback(athlete_id, "a") == ready
    with pytest.raises(IntegrityError), store.transaction() as tx:
        tx.save_feedback(athlete_id, replace(ready, text=None))  # ready needs texts
    with store.transaction() as tx:
        tx.erase_trial_state(athlete_id)
    with store.transaction() as tx:
        assert tx.feedback(athlete_id, "a") is None


def test_a_note_is_kept_replaced_and_erased_with_the_trial(world) -> None:
    store, athlete_id, goal, threshold_id, parameters = world
    p = plan(goal, threshold_id, parameters, PlanStatus.ACTIVE)
    w = workout(
        p.id,
        date(2027, 1, 5),
        SessionType.EASY,
        Volume(10000, VolumeUnit.METRES),
        IntensityRef.Z2,
    )
    with store.transaction() as tx:
        tx.add_plan(athlete_id, p)
        tx.save_workouts(p.id, [w])
        tx.save_attachments(
            athlete_id, [_attached("a", w, AttachmentStatus.CONFIRMED)], NOW
        )
        tx.save_note(athlete_id, "a", "premier jet", NOW)
        tx.save_note(athlete_id, "a", "relu", NOW)
    with store.transaction() as tx:
        assert tx.note(athlete_id, "a") == "relu"
        assert tx.note(athlete_id, "b") is None
        tx.erase_trial_state(athlete_id)
    with store.transaction() as tx:
        assert tx.note(athlete_id, "a") is None


def test_a_proposal_is_kept_one_open_per_kind_and_erased_with_the_trial(
    world,
) -> None:
    from running.domain.proposal import Proposal, ProposalKind, ProposalStatus

    store, athlete_id, goal, threshold_id, parameters = world
    p = plan(goal, threshold_id, parameters, PlanStatus.ACTIVE)
    first = Proposal(
        uuid.uuid7(),
        ProposalKind.DISRUPTION,
        ProposalStatus.OPEN,
        p.id,
        {"reason": "last_minute", "choice": "cancel", "workout_id": "w"},
        date(2026, 12, 27),
        NOW,
        base_plan_version=1,
    )
    with store.transaction() as tx:
        tx.add_plan(athlete_id, p)
        tx.save_proposal(athlete_id, first)
        assert tx.proposals(athlete_id) == [first]
    with pytest.raises(IntegrityError), store.transaction() as tx:
        tx.save_proposal(athlete_id, replace(first, id=uuid.uuid7()))
    with store.transaction() as tx:
        later = replace(first, dismissed_at=NOW)
        tx.save_proposal(athlete_id, later)  # an upsert by id
        assert tx.proposal(first.id) == later
        tx.save_proposal(athlete_id, replace(later, status=ProposalStatus.REFUSED))
        assert tx.proposals(athlete_id) == []
        assert len(tx.proposals(athlete_id, open_only=False)) == 1
        tx.erase_trial_state(athlete_id)
    with store.transaction() as tx:
        assert tx.proposals(athlete_id, open_only=False) == []


def test_overload_episodes_are_kept_one_open_and_feelings_come_in_run_order(
    world,
) -> None:
    from running.domain.overload import Episode, Measured

    store, athlete_id, _, _, parameters = world
    late = Attachment(
        "late", NOW, NOW.date(), 8000, None, AttachmentStatus.UNPLANNED, None
    )
    early = replace(late, icu_activity_id="early", started_at=NOW - timedelta(days=2))
    first = Episode(
        uuid.uuid7(),
        date(2026, 12, 27),
        None,
        ("early", "late"),
        (Measured("resting_hr", 2.0, 56.0, 52.0),),
    )
    with store.transaction() as tx:
        tx.save_attachments(athlete_id, [late, early], NOW)
        tx.add_feeling(athlete_id, GivenFeeling("late", Feeling.HARD, NOW))
        tx.add_feeling(athlete_id, GivenFeeling("early", Feeling.EASY, NOW))
        assert tx.feelings(athlete_id) == [
            ("early", Feeling.EASY),
            ("late", Feeling.HARD),
        ]
        tx.save_overload_episode(athlete_id, first, parameters, NOW)
        assert tx.overload_episodes(athlete_id) == [first]
    with pytest.raises(IntegrityError), store.transaction() as tx:
        tx.save_overload_episode(
            athlete_id, replace(first, id=uuid.uuid7()), parameters, NOW
        )
    with store.transaction() as tx:
        ended = replace(first, ended_on=date(2026, 12, 28))
        tx.save_overload_episode(athlete_id, ended, parameters, NOW)
        assert tx.overload_episodes(athlete_id) == [ended]
        tx.erase_trial_state(athlete_id)
    with store.transaction() as tx:
        assert tx.overload_episodes(athlete_id) == []


def test_calibration_periods_and_parameter_versions_are_kept(world) -> None:
    from running.domain.overload import Dated

    store, athlete_id, _, _, _ = world
    sick = Dated(uuid.uuid7(), date(2026, 2, 3), date(2026, 2, 9), "sick")
    with store.transaction() as tx:
        assert tx.parameters_version(athlete_id) == 1
        tx.add_parameters(athlete_id, 2, replace(P, overload_calibrated=True), NOW)
        assert tx.parameters_version(athlete_id) == 2
        assert tx.current_parameters(athlete_id)[1].overload_calibrated
        tx.add_calibration_episode(athlete_id, sick, NOW)
        assert tx.calibration_episodes(athlete_id) == [sick]
    with pytest.raises(IntegrityError), store.transaction() as tx:
        wrong = Dated(uuid.uuid7(), date(2026, 2, 9), date(2026, 2, 3), "sick")
        tx.add_calibration_episode(athlete_id, wrong, NOW)
    with store.transaction() as tx:
        assert tx.remove_calibration_episode(athlete_id, sick.id)
        assert not tx.remove_calibration_episode(athlete_id, sick.id)
        assert tx.calibration_episodes(athlete_id) == []
