"""Calibration of the overload detector (FR16, AD-29), used by tools/calibrate.

The periods dated by Badr live in `calibration_episode` (AR30). The replay uses the
app's own objective_signals; a setting is retained only if it meets FR16's
criterion, as a new parameter_set version. Otherwise observation only stays.
"""

from dataclasses import replace
from datetime import date
from uuid import UUID, uuid7

from running.application.calendar_day import today
from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store
from running.domain.overload import CALIBRATION_KINDS, Dated, Report, replay


class CalibrationError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def add_episode(
    store: Store,
    clock: Clock,
    athlete_id: UUID,
    starts_on: date,
    ends_on: date,
    kind: str,
) -> Dated:
    if kind not in CALIBRATION_KINDS:
        raise CalibrationError("KIND", f"Type inconnu : {kind} (sick ou fatigue).")
    if ends_on < starts_on:
        raise CalibrationError("ORDER", "La fin est avant le début.")
    with store.transaction() as tx:
        if ends_on > today(tx, clock, athlete_id):
            raise CalibrationError("FUTURE", "Une période passée seulement.")
        episode = Dated(uuid7(), starts_on, ends_on, kind)
        tx.add_calibration_episode(athlete_id, episode, clock.now())
    return episode


def episodes(store: Store, athlete_id: UUID) -> list[Dated]:
    with store.transaction() as tx:
        return tx.calibration_episodes(athlete_id)


def remove_episode(store: Store, athlete_id: UUID, episode_id: UUID) -> None:
    with store.transaction() as tx:
        if not tx.remove_calibration_episode(athlete_id, episode_id):
            raise CalibrationError("NOT_FOUND", "Période introuvable.")


def try_setting(
    store: Store,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    gap_spreads: float | None = None,
) -> Report:
    """Replay the whole history with the current parameters, or another gap."""
    with store.transaction() as tx:
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        dated = tx.calibration_episodes(athlete_id)
    if gap_spreads is not None:
        parameters = replace(parameters, overload_gap_spreads=gap_spreads)
    rest = facts.rest_days(date.min)
    return replay([(r.day, r.resting_hr, r.sleep_s) for r in rest], dated, parameters)


def retain(
    store: Store,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    gap_spreads: float,
) -> int:
    """A new parameter_set version, only when the setting meets the criterion."""
    report = try_setting(store, facts, clock, athlete_id, gap_spreads)
    if not report.met:
        raise CalibrationError(
            "NOT_MET",
            "Critère non atteint : l'observation seule reste active.",
        )
    with store.transaction() as tx:
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        version = tx.parameters_version(athlete_id) + 1
        tx.add_parameters(
            athlete_id,
            version,
            replace(
                parameters, overload_gap_spreads=gap_spreads, overload_calibrated=True
            ),
            clock.now(),
        )
    return version


def set_observation(
    store: Store, clock: Clock, athlete_id: UUID, observation_only: bool
) -> int:
    """Story 8.4: observation only can be left only after a retained calibration."""
    with store.transaction() as tx:
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        if not observation_only and not parameters.overload_calibrated:
            raise CalibrationError(
                "NOT_CALIBRATED",
                "Pas de calibrage retenu : l'observation seule reste active.",
            )
        if parameters.overload_observation_only == observation_only:
            return tx.parameters_version(athlete_id)
        version = tx.parameters_version(athlete_id) + 1
        tx.add_parameters(
            athlete_id,
            version,
            replace(parameters, overload_observation_only=observation_only),
            clock.now(),
        )
    return version
