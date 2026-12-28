"""An Imprévu (FR17, FR19): « Empêchement › Dernière minute » (story 6.3) and
« Malade » (story 6.5).

The athlete answers one question, cancel or move; the app proposes, with its why
and the Séances touched, before and after. Nothing changes before « Confirmer ».
The Épreuve is never proposed: it goes with its Plan only.
"""

import uuid
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from running.application import edit_workout
from running.application.calendar_day import today
from running.application.plans import PlanError, _done, _settings, cancellable
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store, Tx
from running.application.proposals import Handler, replace_open
from running.domain.attachment import AttachmentStatus
from running.domain.intensity import IntensityRef
from running.domain.parameters import Parameters
from running.domain.plan import PlanStatus, StoredWorkout, WorkoutStatus
from running.domain.proposal import (
    Change,
    Effect,
    Proposal,
    ProposalKind,
    ProposalStatus,
)
from running.domain.session import (
    PURPOSES,
    SessionType,
    Volume,
    VolumeUnit,
    build,
    planned_distance_m,
    planned_duration_s,
    title,
)

DAY_NAMES = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
MOVE_WITHIN_DAYS = 7
Choice = Literal["cancel", "move"]


def said(day: date) -> str:
    return f"{DAY_NAMES[day.weekday()]} {day.day}"


def _name(w: StoredWorkout) -> str:
    return str(w.snapshot.get("name", ""))


@dataclass(frozen=True)
class Target:
    """The Séance « Dernière minute » is about, or why there is none."""

    workout: StoredWorkout | None
    none_reason: str | None = None


def _next_seance(tx: Tx, clock: Clock, athlete_id: UUID) -> Target:
    active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
    if not active:
        return Target(None, "Aucun Plan en cours.")
    day = today(tx, clock, athlete_id)
    coming = sorted(
        (
            w
            for w in tx.workouts(active[0].id)
            if w.status is WorkoutStatus.PLANNED and w.day >= day
        ),
        key=lambda w: w.day,
    )
    if not coming:
        return Target(None, "Plus aucune Séance à venir.")
    first = coming[0]
    if first.kind is SessionType.RACE:
        return Target(None, "Ta prochaine Séance est ton Épreuve : rien n'est proposé.")
    if not cancellable(tx, clock, athlete_id, first):
        return Target(None, "Ta Séance du jour a déjà sa Course.")
    return Target(first)


def last_minute_target(store: Store, clock: Clock, athlete_id: UUID) -> Target:
    with store.transaction() as tx:
        return _next_seance(tx, clock, athlete_id)


def _move_day(c: edit_workout.Context, done) -> tuple[date, edit_workout.Judged] | None:
    """The first free day within a week that keeps every safety cap, preferably
    one of the athlete's days."""
    fallback = None
    for n in range(1, MOVE_WITHIN_DAYS + 1):
        day = max(c.today, c.workout.day) + timedelta(days=n)
        if edit_workout._greyed(c, day) is not None:
            continue
        judged = edit_workout.judge(c, done, replace(c.workout, day=day))
        if judged.blocking:
            continue
        if not judged.infos and not judged.warnings:
            return day, judged
        fallback = fallback or (day, judged)
    return fallback


def compute(
    tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID, p: Proposal
) -> Effect | None:
    if p.payload["reason"] == "sick":
        return _sick(tx, clock, athlete_id, p)
    workout_id = UUID(p.payload["workout_id"])
    try:
        c, races = edit_workout._context(tx, clock, athlete_id, workout_id)
    except PlanError:
        return None  # done, cancelled or gone since: moot
    w = c.workout
    subject = f"{_name(w)} du {said(w.day)}"
    if p.payload["choice"] == "cancel":
        return Effect(
            subject=subject,
            why="Empêchement de dernière minute : la Séance est annulée et retirée "
            "de ta montre. Le reste du Plan ne bouge pas.",
            changes=(
                Change(w.id, _name(w), w.day, w.distance_m, cancel_reason="disruption"),
            ),
        )
    found = _move_day(c, _done(facts, c.today, races))
    if found is None:
        return Effect(
            subject=subject,
            why="Aucun jour libre dans la semaine ne garde tes garde-fous : "
            "annule-la plutôt.",
        )
    day, judged = found
    notes = " ".join(judged.warnings + judged.infos)
    return Effect(
        subject=subject,
        why=f"Empêchement de dernière minute : la Séance passe au {said(day)}, "
        "premier jour libre qui garde tes garde-fous." + (f" {notes}" if notes else ""),
        changes=(
            Change(
                w.id,
                _name(w),
                w.day,
                w.distance_m,
                after_name=_name(w),
                after_day=day,
                after_distance_m=w.distance_m,
            ),
        ),
    )


def apply(tx: Tx, clock: Clock, athlete_id: UUID, p: Proposal, effect: Effect) -> None:
    now = clock.now()
    for change in effect.changes:
        w = tx.workout(change.workout_id)
        assert w is not None
        if change.cancelled:
            reason = change.cancel_reason or "disruption"
            tx.save_workouts(
                w.plan_id,
                [
                    replace(
                        w,
                        status=WorkoutStatus.CANCELLED,
                        snapshot={**w.snapshot, "cancel_reason": reason},
                    )
                ],
            )
            tx.enqueue_publication(athlete_id, w.id, "delete", now)
        elif change.after_kind is not None:
            assert change.after_distance_m is not None
            easy = _footing(tx, athlete_id, w, change.after_distance_m)
            tx.save_workouts(w.plan_id, [easy])
            tx.enqueue_publication(athlete_id, w.id, "upsert", now)
        else:
            assert change.after_day is not None
            moved = replace(w, day=change.after_day)
            if change.after_distance_m is not None:
                moved = replace(moved, distance_m=change.after_distance_m)
            tx.save_workouts(w.plan_id, [moved])
            tx.enqueue_publication(athlete_id, w.id, "upsert", now)


HANDLER = Handler(compute=compute, apply=apply)


def propose_last_minute(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID, choice: Choice
) -> tuple[Proposal, Effect]:
    """The answer to « Annuler ou déplacer ? »: a proposal, nothing changed yet."""
    with store.transaction() as tx:
        target = _next_seance(tx, clock, athlete_id)
        if target.workout is None:
            raise PlanError("NOTHING_TO_PROPOSE", target.none_reason or "")
        plan = tx.plan(target.workout.plan_id)
        assert plan is not None
        proposal = Proposal(
            id=uuid.uuid7(),
            kind=ProposalKind.DISRUPTION,
            status=ProposalStatus.OPEN,
            plan_id=plan.id,
            payload={
                "reason": "last_minute",
                "choice": choice,
                "workout_id": str(target.workout.id),
            },
            proposed_on=today(tx, clock, athlete_id),
            created_at=clock.now(),
            base_plan_version=plan.version,
        )
        effect = compute(tx, facts, clock, athlete_id, proposal)
        assert effect is not None
        replace_open(tx, athlete_id, proposal)
    return proposal, effect


# --- « Malade » (story 6.5) ---

ENDURANCE = frozenset({SessionType.EASY, SessionType.LONG, SessionType.RECOVERY})
# Shown before the buttons: when to see a doctor. Never a diagnosis.
ALARM_SIGNS = (
    "Consulte un médecin sans attendre en cas de douleur dans la poitrine, "
    "d'essoufflement au repos, de palpitations, de malaise, ou de fièvre au-dessus "
    "de 39 °C ou qui dure plus de 3 jours."
)


def _footing(tx: Tx, athlete_id: UUID, w: StoredWorkout, metres: int) -> StoredWorkout:
    """The same day as an endurance footing of `metres`, built by the builder."""
    plan = tx.plan(w.plan_id)
    assert plan is not None
    settings = _settings(tx, athlete_id, plan)
    volume = Volume(max(1000, round(metres / 100) * 100), VolumeUnit.METRES)
    blocks = build(SessionType.EASY, volume, IntensityRef.Z2, settings)
    return replace(
        w,
        kind=SessionType.EASY,
        ref=IntensityRef.Z2,
        volume=volume,
        blocks=blocks,
        distance_m=planned_distance_m(blocks, settings),
        duration_s=planned_duration_s(blocks, settings),
        purpose=PURPOSES[SessionType.EASY],
        justification=None,
        snapshot={
            **w.snapshot,
            "name": title(SessionType.EASY, volume, blocks),
            "adjusted": "sick",
        },
    )


def _to_footing(tx: Tx, athlete_id: UUID, w: StoredWorkout, metres: int) -> Change:
    easy = _footing(tx, athlete_id, w, metres)
    return Change(
        w.id,
        _name(w),
        w.day,
        w.distance_m,
        after_name=_name(easy),
        after_day=w.day,
        after_distance_m=easy.volume.amount,
        after_kind=SessionType.EASY.value,
    )


def _cancel(w: StoredWorkout) -> Change:
    return Change(w.id, _name(w), w.day, w.distance_m, cancel_reason="sick")


def sick_end(payload: dict, p: Parameters) -> date:
    """The last day of the protocol; the normal comes back the day after."""
    j0 = date.fromisoformat(payload["day"])
    days = p.sick_fever_normal_day if payload["fever"] else p.sick_mild_endurance_days
    return j0 + timedelta(days=days - 1)


def _sick(tx: Tx, clock: Clock, athlete_id: UUID, p: Proposal) -> Effect | None:
    plan = tx.plan(p.plan_id) if p.plan_id else None
    if plan is None or plan.status is not PlanStatus.ACTIVE:
        return None
    params = tx.parameters(plan.parameter_set_id)
    assert params is not None
    j0 = date.fromisoformat(p.payload["day"])
    first = max(j0, today(tx, clock, athlete_id))
    end = sick_end(p.payload, params)
    held = {
        a.workout_id
        for a in tx.attachments(athlete_id)
        if a.status in (AttachmentStatus.PROPOSED, AttachmentStatus.CONFIRMED)
    }
    window = sorted(
        (
            w
            for w in tx.workouts(plan.id)
            if w.status is WorkoutStatus.PLANNED
            and first <= w.day <= end
            and w.id not in held
        ),
        key=lambda w: w.day,
    )
    changes: list[Change] = []
    if p.payload["fever"]:
        rest_end = j0 + timedelta(days=params.sick_fever_rest_days - 1)
        normal = end + timedelta(days=1)
        last_step: date | None = None
        steps = 0
        for w in window:
            gap_ok = (
                last_step is None
                or (w.day - last_step).days >= params.sick_return_gap_days
            )
            if w.day <= rest_end or w.kind is SessionType.RACE or not gap_ok:
                changes.append(_cancel(w))
                continue
            pct = params.sick_return_pct[0 if steps == 0 else 1]
            changes.append(_to_footing(tx, athlete_id, w, w.distance_m * pct // 100))
            last_step, steps = w.day, steps + 1
        why = (
            "Fièvre ou symptômes sous le cou : repos complet jusqu'au "
            f"{said(rest_end)}, puis reprise en endurance par paliers d'au moins "
            f"48 h, et retour à la normale le {said(normal)}."
        )
    else:
        normal = end + timedelta(days=1)
        for w in window:
            if w.kind is SessionType.RACE:
                changes.append(_cancel(w))
            elif w.day == j0:
                if p.payload.get("today_choice") == "cancel":
                    changes.append(_cancel(w))
                else:
                    shorter = w.distance_m * params.sick_mild_shorten_pct // 100
                    changes.append(_to_footing(tx, athlete_id, w, shorter))
            elif w.kind not in ENDURANCE:
                changes.append(_to_footing(tx, athlete_id, w, w.distance_m))
        why = (
            "Symptômes au-dessus du cou seulement : "
            + (
                "ta Séance du jour est annulée"
                if p.payload.get("today_choice") == "cancel"
                else "ta Séance du jour devient un footing raccourci d'un tiers"
            )
            + f", puis endurance seule jusqu'au {said(end)}. Retour à la normale le "
            f"{said(normal)}."
        )
    if not changes:
        why += " Aucune Séance à changer."
    return Effect(
        subject=f"Malade depuis le {said(j0)}",
        why=why,
        changes=tuple(changes),
        ends_on=end,
    )


def propose_sick(
    store: Store,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    fever: bool,
    today_choice: Literal["shorten", "cancel"] | None,
) -> tuple[Proposal, Effect]:
    """« Malade »: a new declaration replaces the open one, never adds to it."""
    with store.transaction() as tx:
        active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
        if not active:
            raise PlanError("NOTHING_TO_PROPOSE", "Aucun Plan en cours.")
        plan = active[0]
        proposal = Proposal(
            id=uuid.uuid7(),
            kind=ProposalKind.DISRUPTION,
            status=ProposalStatus.OPEN,
            plan_id=plan.id,
            payload={
                "reason": "sick",
                "fever": fever,
                "today_choice": None if fever else (today_choice or "shorten"),
                "day": today(tx, clock, athlete_id).isoformat(),
            },
            proposed_on=today(tx, clock, athlete_id),
            created_at=clock.now(),
            base_plan_version=plan.version,
        )
        effect = _sick(tx, clock, athlete_id, proposal)
        assert effect is not None
        replace_open(tx, athlete_id, proposal)
    return proposal, effect


def illness(tx: Tx, clock: Clock, athlete_id: UUID, p: Parameters) -> str | None:
    """The protocol in progress, for a generation (story 6.5): the latest one
    confirmed, until its end."""
    sick = [
        x
        for x in tx.proposals(athlete_id, open_only=False)
        if x.kind is ProposalKind.DISRUPTION
        and x.status is ProposalStatus.CONFIRMED
        and x.payload.get("reason") == "sick"
    ]
    if not sick:
        return None
    latest = max(sick, key=lambda x: x.created_at)
    end = sick_end(latest.payload, p)
    if end < today(tx, clock, athlete_id):
        return None
    j0 = date.fromisoformat(latest.payload["day"])
    if latest.payload["fever"]:
        rest_end = j0 + timedelta(days=p.sick_fever_rest_days - 1)
        return (
            f"Malade (fièvre ou sous le cou) depuis le {j0.isoformat()} : aucune "
            f"séance jusqu'au {rest_end.isoformat()}, puis footings en endurance "
            f"espacés d'au moins 48 h jusqu'au {end.isoformat()}."
        )
    return (
        f"Malade (au-dessus du cou) depuis le {j0.isoformat()} : endurance seule "
        f"(footing Z2) jusqu'au {end.isoformat()}."
    )
