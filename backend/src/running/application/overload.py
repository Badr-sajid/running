"""evaluate_overload (FR16, AD-29): after a Ressenti and after each sync, idempotent.

An episode opens on 3 🥵 in a row and a degraded objective signal, and ends when
they no longer hold. With overload_observation_only (the default, AR45) it is only
recorded and shown in the Profil: the Plan never changes. Once a calibration is
retained and observation only left, it also proposes a lightening (story 8.4).
"""

from dataclasses import replace
from datetime import date, timedelta
from uuid import UUID, uuid7

from running.application import adjust
from running.application.calendar_day import local_day, today
from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store, Tx
from running.application.proposals import Handler, replace_open
from running.domain.attachment import AttachmentStatus
from running.domain.overload import (
    SLEEP,
    Decision,
    Episode,
    Measured,
    Signal,
    measured,
    new_fact,
    objective_signals,
    overload_decision,
)
from running.domain.parameters import Parameters
from running.domain.plan import PlanStatus, WorkoutStatus
from running.domain.proposal import Effect, Proposal, ProposalKind, ProposalStatus
from running.domain.session import SessionType

DAY_NAMES = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def signals(
    facts: DecisionFacts, day: date, parameters: Parameters
) -> tuple[Signal, Signal]:
    since = day - timedelta(
        days=parameters.overload_baseline_window_days + parameters.overload_recent_days
    )
    rest = facts.rest_days(since)
    return objective_signals(
        [(r.day, r.resting_hr, r.sleep_s) for r in rest], day, parameters
    )


def evaluate(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID
) -> Episode | None:
    """The episode opened by this evaluation, if any."""
    with store.transaction() as tx:
        parameter_set_id, parameters = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
        decision = overload_decision(
            tx.feelings(athlete_id), signals(facts, day, parameters), parameters
        )
        episodes = tx.overload_episodes(athlete_id)
        opened = next((e for e in episodes if e.open), None)
        if opened is not None and _decided(tx, opened):
            # Its proposal was confirmed or refused: the episode is over (AD-29).
            opened = _end(tx, athlete_id, opened, day, parameter_set_id, clock)
            episodes = tx.overload_episodes(athlete_id)
        elif opened is not None:
            if decision is None:
                _end(tx, athlete_id, opened, day, parameter_set_id, clock)
            return None  # no second episode while one is open
        if decision is None:
            return None
        if episodes and not new_fact(episodes[-1], decision):
            return None
        episode = Episode(uuid7(), day, None, decision.hard_runs, measured(decision))
        proposal = _propose(tx, clock, athlete_id, day, parameters, decision, episode)
        if proposal is not None:
            episode = replace(episode, proposal_id=proposal.id)
        tx.save_overload_episode(athlete_id, episode, parameter_set_id, clock.now())
        return episode


def _decided(tx: Tx, episode: Episode) -> bool:
    if episode.proposal_id is None:
        return False
    p = tx.proposal(episode.proposal_id)
    return p is not None and p.status in (
        ProposalStatus.CONFIRMED,
        ProposalStatus.REFUSED,
    )


def _end(
    tx: Tx,
    athlete_id: UUID,
    episode: Episode,
    day: date,
    parameter_set_id: UUID,
    clock: Clock,
) -> Episode:
    """Ended; its proposal, still open, goes with it: the signals are back."""
    ended = replace(episode, ended_on=day)
    tx.save_overload_episode(athlete_id, ended, parameter_set_id, clock.now())
    if episode.proposal_id is not None:
        p = tx.proposal(episode.proposal_id)
        if p is not None and p.status is ProposalStatus.OPEN:
            tx.save_proposal(athlete_id, replace(p, status=ProposalStatus.OBSOLETE))
    return ended


def _recently_lightened(
    tx: Tx, athlete_id: UUID, day: date, parameters: Parameters
) -> bool:
    return any(
        p.kind is ProposalKind.OVERLOAD
        and p.status is ProposalStatus.CONFIRMED
        and p.decided_at is not None
        and (day - local_day(tx, athlete_id, p.decided_at)).days
        < parameters.overload_light_days
        for p in tx.proposals(athlete_id, open_only=False)
    )


def _propose(
    tx: Tx,
    clock: Clock,
    athlete_id: UUID,
    day: date,
    parameters: Parameters,
    decision: Decision,
    episode: Episode,
) -> Proposal | None:
    """Story 8.4: a lightening, never in observation only, never within 7 days of
    the last one (AD-29)."""
    if parameters.overload_observation_only:
        return None
    if _recently_lightened(tx, athlete_id, day, parameters):
        return None
    active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
    if not active:
        return None
    plan = active[0]
    proposal = Proposal(
        id=uuid7(),
        kind=ProposalKind.OVERLOAD,
        status=ProposalStatus.OPEN,
        plan_id=plan.id,
        payload={
            "episode_id": str(episode.id),
            "firm": decision.firm,
            "measured": [
                {"name": m.name, "recent": m.recent, "mean": m.mean}
                for m in episode.measured
            ],
        },
        proposed_on=day,
        created_at=clock.now(),
        base_plan_version=plan.version,
    )
    replace_open(tx, athlete_id, proposal)
    return proposal


def _hm(seconds: float) -> str:
    minutes = round(seconds / 60)
    return f"{minutes // 60} h {minutes % 60:02d}"


def _gap_line(m: Measured | dict) -> str:
    name, recent, mean = (
        (m.name, m.recent, m.mean)
        if isinstance(m, Measured)
        else (m["name"], m["recent"], m["mean"])
    )
    if name == SLEEP:
        return (
            f"ton sommeil est de {_hm(recent)} sur 7 jours, contre {_hm(mean)} "
            "d'habitude"
        )
    return (
        f"ta FC au repos est à {round(recent)} bpm sur 7 jours, contre "
        f"{round(mean)} d'habitude"
    )


def _said(day: date) -> str:
    return f"{DAY_NAMES[day.weekday()]} {day.day}"


def compute(
    tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID, p: Proposal
) -> Effect | None:
    """The coming 7 days as endurance, lighter by 20 %, or 40 % when both signals
    agree; its why cites the measured gap, never a diagnosis (FR16)."""
    plan = tx.plan(p.plan_id) if p.plan_id else None
    if plan is None or plan.status is not PlanStatus.ACTIVE:
        return None
    params = tx.parameters(plan.parameter_set_id)
    assert params is not None
    pct = params.overload_light_pct[1 if p.payload["firm"] else 0]
    first = today(tx, clock, athlete_id)
    end = first + timedelta(days=params.overload_light_days - 1)
    held = {
        a.workout_id
        for a in tx.attachments(athlete_id)
        if a.status in (AttachmentStatus.PROPOSED, AttachmentStatus.CONFIRMED)
    }
    coming = sorted(
        (
            w
            for w in tx.workouts(plan.id)
            if w.status is WorkoutStatus.PLANNED
            and first <= w.day <= end
            and w.id not in held
            and w.kind is not SessionType.RACE
        ),
        key=lambda w: w.day,
    )
    changes = tuple(
        adjust.footing_change(
            tx, athlete_id, w, w.distance_m * (100 - pct) // 100, "overload"
        )
        for w in coming
    )
    gaps = " et ".join(_gap_line(m) for m in p.payload["measured"])
    why = (
        f"Tes {params.overload_hard_streak} dernières Courses étaient 🥵, et {gaps}. "
        f"Je te propose d'alléger de {pct} % : tes Séances deviennent de "
        f"l'endurance jusqu'au {_said(end)}."
    )
    if not changes:
        why += " Aucune Séance à changer d'ici là."
    return Effect(subject="Fatigue observée", why=why, changes=changes, ends_on=end)


def apply(tx: Tx, clock: Clock, athlete_id: UUID, p: Proposal, effect: Effect) -> None:
    adjust.apply_changes(tx, clock, athlete_id, effect.changes)
    day = today(tx, clock, athlete_id)
    for change in effect.changes:
        w = tx.workout(change.workout_id)
        assert w is not None
        # FR22: not made heavier again before 7 days (edit_workout).
        tx.save_workouts(
            w.plan_id, [replace(w, snapshot={**w.snapshot, "adjusted_on": str(day)})]
        )


HANDLER = Handler(compute=compute, apply=apply)


def episodes(store: Store, athlete_id: UUID, limit: int = 5) -> list[Episode]:
    """The latest episodes, newest first, for the Profil follow-up."""
    with store.transaction() as tx:
        return list(reversed(tx.overload_episodes(athlete_id)))[:limit]
