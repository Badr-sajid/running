"""Story 5.4: the Bilan of an ended Plan, frozen the first time it can be computed.

It waits for every Ressenti of the Plan's runs (AR28): until then the screen asks
for them first. No AI: counts and averages only (FR8)."""

from dataclasses import dataclass
from datetime import date
from uuid import UUID
from zoneinfo import ZoneInfo

from running.application.calendar_day import DEFAULT_TIMEZONE, today
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts, DescriptiveFacts
from running.application.ports.store import Store
from running.domain.attachment import AttachmentStatus
from running.domain.compliance import Status
from running.domain.local_date import local_date
from running.domain.plan import CANCEL_REASONS, PlanRecord, PlanStatus
from running.domain.review import Effort, Review, RunLine, review

ENDED = {PlanStatus.FINISHED: "finished", PlanStatus.CANCELLED: "cancelled"}
SINCE_EVER = date(2000, 1, 1)


class ReviewError(Exception):
    def __init__(self, code: str, message: str, pending: list[str] | None = None):
        super().__init__(message)
        self.code = code
        self.pending = pending or []


def plan_review(
    store: Store,
    facts: DecisionFacts,
    descriptive: DescriptiveFacts,
    clock: Clock,
    athlete_id: UUID,
    plan_id: UUID,
) -> Review:
    with store.transaction() as tx:
        stored = tx.review(plan_id)
        if stored is not None:
            return Review.from_json(stored)
        plan = tx.plan(plan_id)
        if plan is None:
            raise ReviewError("PLAN_NOT_FOUND", "Plan introuvable.")
        if plan.status not in ENDED:
            raise ReviewError("PLAN_NOT_ENDED", "Le Bilan vient à la fin du Plan.")
    result = _compute(store, facts, descriptive, athlete_id, plan)
    with store.transaction() as tx:
        if tx.review(plan_id) is None:  # frozen once (AR28)
            tx.save_review(athlete_id, plan_id, result.to_json(), clock.now())
    return result


class _NoLoad:
    """The generation decides on decision facts only: no CTL read (NFR10)."""

    def load_days(self, since: date) -> list:
        return []

    def temperature_c(self, icu_activity_id: str) -> float | None:
        return None


def previous_review(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID
) -> Review | None:
    """What the next Plan starts from (story 5.6): the Bilan of the last closed
    Plan, or for a Plan still active a provisional one at today's date. Never saved
    here. None for a first Plan. Raises FEELING_REQUIRED while a Ressenti misses."""
    with store.transaction() as tx:
        newest = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE, *ENDED}))
        if not newest:
            return None
        plan = newest[0]
        stored = tx.review(plan.id)
        day = today(tx, clock, athlete_id)
    if stored is not None:
        return Review.from_json(stored)
    if plan.status is PlanStatus.ACTIVE:
        return _compute(store, facts, _NoLoad(), athlete_id, plan, until=day)
    # Not opened yet: computed, not frozen here, so the Bilan the athlete opens
    # still carries its CTL.
    return _compute(store, facts, _NoLoad(), athlete_id, plan)


def _compute(
    store: Store,
    facts: DecisionFacts,
    descriptive: DescriptiveFacts,
    athlete_id: UUID,
    plan: PlanRecord,
    until: date | None = None,
) -> Review:
    with store.transaction() as tx:
        goal = tx.goal(plan.goal_id)
        assert goal is not None
        workouts = tx.workouts(plan.id)
        profile = tx.profile(athlete_id)
        zone = ZoneInfo(profile.timezone if profile else DEFAULT_TIMEZONE)
        first_day = min(w.day for w in workouts)
        last_day = max(w.day for w in workouts)
        if plan.status is PlanStatus.CANCELLED and plan.ended_at is not None:
            last_day = min(last_day, local_date(plan.ended_at, zone))
        if until is not None:  # a provisional Bilan, at today's date
            last_day = max(first_day, min(last_day, until))
            workouts = [w for w in workouts if w.day <= last_day]
        ids = {w.id for w in workouts}
        mine = [
            a
            for a in tx.attachments(athlete_id)
            if (a.status is AttachmentStatus.CONFIRMED and a.workout_id in ids)
            or (
                # « Non, course libre » is a Course libre like the others.
                a.status is not AttachmentStatus.CONFIRMED
                and first_day <= a.day <= last_day
            )
        ]
        feelings = {
            a.icu_activity_id: tx.feeling(athlete_id, a.icu_activity_id) for a in mine
        }
        pending = [
            a.icu_activity_id
            for a in mine
            if feelings[a.icu_activity_id] is None
            or a.status is AttachmentStatus.PROPOSED
        ]
        if pending:
            raise ReviewError(
                "FEELING_REQUIRED",
                "Donne d'abord ton Ressenti sur les Courses de ce Plan.",
                pending,
            )
        compliances = {c.icu_activity_id: c for c in tx.compliances(athlete_id)}
        sync = tx.sync_status(athlete_id)
    lines = []
    for a in mine:
        summary = facts.run(a.icu_activity_id)
        c = compliances.get(a.icu_activity_id)
        given = feelings[a.icu_activity_id]
        assert given is not None
        lines.append(
            RunLine(
                icu_activity_id=a.icu_activity_id,
                day=a.day,
                distance_m=summary.distance_m if summary else a.distance_m,
                moving_time_s=summary.moving_time_s if summary else 0,
                feeling=given.value,
                workout_id=str(a.workout_id)
                if a.status is AttachmentStatus.CONFIRMED
                else None,
                score_pct=c.result.score_pct if c else None,
                evaluable=c is not None and c.result.status is Status.EVALUATED,
                respected=c.result.respected if c else None,
            )
        )
    efforts = [
        Effort(e.distance_m, e.time_s, e.day)
        for e in facts.best_efforts(SINCE_EVER)
        if e.basis == "real"  # a record is a time really run, never a GAP
    ]
    ctl = [
        d.ctl
        for d in descriptive.load_days(first_day)
        if d.day <= last_day and d.ctl is not None
    ]
    return review(
        plan_id=str(plan.id),
        ended=ENDED.get(plan.status, "active"),
        first_day=first_day,
        last_day=last_day,
        goal_distance_m=goal.goal.distance_m,
        goal_time_s=goal.goal.time_s,
        race=goal.goal.race,
        workouts=workouts,
        runs=sorted(lines, key=lambda r: r.day),
        cancel_reasons=CANCEL_REASONS,
        efforts_during=[e for e in efforts if first_day <= e.day <= last_day],
        efforts_before=[e for e in efforts if e.day < first_day],
        ctl=ctl,
        partial=sync is not None and not sync.reception_ok,
    )


@dataclass(frozen=True)
class PastPlan:
    plan_id: UUID
    ended: str  # finished or cancelled
    first_day: date
    last_day: date
    goal_distance_m: int
    race: bool


def history(store: Store, clock: Clock, athlete_id: UUID) -> list[PastPlan]:
    """Plan › Historique (story 5.5): the closed Plans, newest first."""
    out = []
    with store.transaction() as tx:
        profile = tx.profile(athlete_id)
        zone = ZoneInfo(profile.timezone if profile else DEFAULT_TIMEZONE)
        for plan in tx.plans(athlete_id, frozenset(ENDED)):
            workouts = tx.workouts(plan.id)
            goal = tx.goal(plan.goal_id)
            if not workouts or goal is None:
                continue
            last = max(w.day for w in workouts)
            if plan.status is PlanStatus.CANCELLED and plan.ended_at is not None:
                last = min(last, local_date(plan.ended_at, zone))
            out.append(
                PastPlan(
                    plan.id,
                    ENDED[plan.status],
                    min(w.day for w in workouts),
                    last,
                    goal.goal.distance_m,
                    goal.goal.race,
                )
            )
    return out


def latest_review_plan(store: Store, athlete_id: UUID) -> UUID | None:
    """The last ended Plan, for « Voir ton bilan » (UX-DR6)."""
    with store.transaction() as tx:
        ended = tx.plans(athlete_id, frozenset(ENDED))
    return ended[0].id if ended else None
