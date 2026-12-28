"""Pace threshold: first estimate, correction, reading (FR-2, FR-23, AD-27).

A decision use case: it only reads DecisionFacts (AD-26).
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from running.application.calendar_day import today
from running.application.parameters import current_parameters
from running.application.plans import reresolve
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store, Tx
from running.domain.pace_threshold import (
    Effort,
    Estimate,
    NoEstimate,
    Origin,
    ThresholdStatus,
    ThresholdVersion,
    bootstrap,
    check_plausible,
    in_force,
)
from running.domain.parameters import Parameters

log = logging.getLogger(__name__)

CORRECTED_BY_YOU = "Corrigé par toi"


class ThresholdBeforeProfile(Exception):
    code = "PROFILE_NOT_VALIDATED"


def _efforts(facts: DecisionFacts, day: date, parameters: Parameters) -> list[Effort]:
    since = day - timedelta(days=parameters.threshold_bootstrap_window_days)
    return [
        Effort(e.day, e.distance_m, e.time_s, e.basis)
        for e in facts.best_efforts(since)
    ]


def bootstrap_threshold(
    store: Store, facts: DecisionFacts, clock: Clock, athlete_id: UUID
) -> None:
    """When history_ready becomes true: one estimate, kept as `estimated` (AD-27)."""
    with store.transaction() as tx:
        if tx.thresholds(athlete_id):
            return
        parameter_set_id, parameters = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
    result = bootstrap(_efforts(facts, day, parameters), day, parameters)
    if isinstance(result, NoEstimate):
        log.info("no first pace threshold: %s", result.reason)
        return
    with store.transaction() as tx:
        if tx.thresholds(athlete_id):
            return
        tx.add_threshold(
            athlete_id,
            ThresholdVersion(
                uuid.uuid7(),
                result.s_per_km,
                Origin.INITIAL,
                ThresholdStatus.ESTIMATED,
                result.reason,
                day,
                None,
                None,
            ),
            parameter_set_id,
            clock.now(),
        )


@dataclass(frozen=True)
class Proposal:
    s_per_km: int | None
    reason: str


def first_proposal(
    tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID
) -> Proposal:
    """What the profile form offers: the stored estimate, else why there is none."""
    estimated = [
        v for v in tx.thresholds(athlete_id) if v.status is ThresholdStatus.ESTIMATED
    ]
    if estimated:
        latest = max(estimated, key=lambda v: v.estimated_on)
        return Proposal(latest.s_per_km, latest.reason)
    _, parameters = current_parameters(tx, athlete_id, clock.now())
    day = today(tx, clock, athlete_id)
    result = bootstrap(_efforts(facts, day, parameters), day, parameters)
    if isinstance(result, Estimate):
        return Proposal(result.s_per_km, result.reason)
    return Proposal(None, result.reason)


def confirm_in(
    tx: Tx, clock: Clock, athlete_id: UUID, s_per_km: int, *, onboarding: bool
) -> ThresholdVersion:
    """Confirm a value inside the caller's transaction (AD-27).

    At onboarding, the stored estimate is confirmed as `initial` if the value is
    unchanged; any other value is a `manual` version. Every open estimate is rejected.
    """
    parameter_set_id, parameters = current_parameters(tx, athlete_id, clock.now())
    check_plausible(s_per_km, parameters)
    now = clock.now()
    day = today(tx, clock, athlete_id)
    estimated = [
        v for v in tx.thresholds(athlete_id) if v.status is ThresholdStatus.ESTIMATED
    ]
    for version in estimated:
        if onboarding and version.s_per_km == s_per_km:
            tx.set_threshold_status(version.id, ThresholdStatus.CONFIRMED, day, now)
            return ThresholdVersion(
                version.id,
                s_per_km,
                version.origin,
                ThresholdStatus.CONFIRMED,
                version.reason,
                version.estimated_on,
                day,
                now,
            )
    for version in estimated:
        tx.set_threshold_status(version.id, ThresholdStatus.REJECTED)
    manual = ThresholdVersion(
        uuid.uuid7(),
        s_per_km,
        Origin.MANUAL,
        ThresholdStatus.CONFIRMED,
        CORRECTED_BY_YOU,
        day,
        day,
        now,
    )
    tx.add_threshold(athlete_id, manual, parameter_set_id, now)
    return manual


def correct_threshold(
    store: Store, clock: Clock, athlete_id: UUID, s_per_km: int
) -> bool:
    """« Corriger » : in force at once, without a proposal (FR-23). The Plans take the
    new paces in the same transaction (AR53); True if a publication is to be sent."""
    with store.transaction() as tx:
        if tx.profile(athlete_id) is None:
            # Before validation, the profile form confirms the first threshold.
            raise ThresholdBeforeProfile()
        manual = confirm_in(tx, clock, athlete_id, s_per_km, onboarding=False)
        return reresolve(tx, clock, athlete_id, manual)


@dataclass(frozen=True)
class ThresholdView:
    in_force: ThresholdVersion | None
    history: list[ThresholdVersion]  # confirmed versions, newest first
    min_s_per_km: int
    max_s_per_km: int


def threshold_view(store: Store, clock: Clock, athlete_id: UUID) -> ThresholdView:
    with store.transaction() as tx:
        versions = tx.thresholds(athlete_id)
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
    confirmed = [v for v in versions if v.status is ThresholdStatus.CONFIRMED]
    confirmed.sort(key=lambda v: (v.effective_from, v.confirmed_at), reverse=True)
    return ThresholdView(
        in_force(versions, day),
        confirmed,
        parameters.threshold_min_s_per_km,
        parameters.threshold_max_s_per_km,
    )
