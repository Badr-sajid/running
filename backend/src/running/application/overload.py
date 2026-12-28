"""evaluate_overload (FR16, AD-29): after a Ressenti and after each sync, idempotent.

An episode opens on 3 🥵 in a row and a degraded objective signal, and ends when
they no longer hold. With overload_observation_only (the default, AR45) it is only
recorded and shown in the Profil: the Plan never changes.
"""

from dataclasses import replace
from datetime import date, timedelta
from uuid import UUID, uuid7

from running.application.calendar_day import today
from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store, Tx
from running.domain.overload import (
    Episode,
    Signal,
    measured,
    new_fact,
    objective_signals,
    overload_decision,
)
from running.domain.parameters import Parameters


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
        if opened is not None:
            if decision is None:
                _end(tx, athlete_id, opened, day, parameter_set_id, clock)
            return None  # no second episode while one is open
        if decision is None:
            return None
        if episodes and not new_fact(episodes[-1], decision):
            return None
        episode = Episode(uuid7(), day, None, decision.hard_runs, measured(decision))
        tx.save_overload_episode(athlete_id, episode, parameter_set_id, clock.now())
        return episode


def _end(
    tx: Tx,
    athlete_id: UUID,
    episode: Episode,
    day: date,
    parameter_set_id: UUID,
    clock: Clock,
) -> None:
    tx.save_overload_episode(
        athlete_id, replace(episode, ended_on=day), parameter_set_id, clock.now()
    )


def episodes(store: Store, athlete_id: UUID, limit: int = 5) -> list[Episode]:
    """The latest episodes, newest first, for the Profil follow-up."""
    with store.transaction() as tx:
        return list(reversed(tx.overload_episodes(athlete_id)))[:limit]
