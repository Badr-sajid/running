"""Runner profile: complete, validate, read, update (FR-2, FR-3)."""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from uuid import UUID

from running.application.calendar_day import today
from running.application.feelings import hidden
from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.facts import BestEffort, DecisionFacts, DescriptiveFacts
from running.application.ports.store import Store
from running.application.threshold import Proposal, confirm_in, first_proposal
from running.domain.hr_zones import HrZones, to_five
from running.domain.overload import Episode, Signal, objective_signals
from running.domain.runner_profile import InvalidProfile, RunnerProfile, check
from running.domain.trends import Trend, trend


class ProfileAlreadyValidated(Exception):
    code = "PROFILE_ALREADY_VALIDATED"


class ProfileNotValidated(Exception):
    code = "PROFILE_NOT_VALIDATED"


@dataclass(frozen=True)
class Records:
    efforts: list[BestEffort]  # the best per distance
    basis: str  # "gap", or "real" when no GAP exists anywhere (AD-3)
    covers_since: date | None


@dataclass(frozen=True)
class ProfileView:
    profile: RunnerProfile | None
    records: Records
    resting_hr: Trend
    sleep_s: Trend
    ctl: Trend  # descriptive: shown as "indicatif", never used in a decision
    hr_zones: HrZones
    proposal: Proposal | None  # only before validation
    trend_days: int
    # Fatigue follow-up (epic 8): the two objective signals and their Ligne de base.
    signals: tuple[Signal, Signal]
    observation_only: bool
    episodes: list[Episode]  # newest first, the last five


def records(facts: DecisionFacts, hidden: frozenset[str] = frozenset()) -> Records:
    """The best effort per distance; a run waiting for its Ressenti is left out
    until it is given (AD-23)."""
    since = facts.streams_cover_since()
    if since is None:
        return Records([], "gap", None)
    efforts = [e for e in facts.best_efforts(since) if e.icu_activity_id not in hidden]
    basis = "gap" if any(e.basis == "gap" for e in efforts) else "real"
    best: dict[int, BestEffort] = {}
    for effort in efforts:
        if effort.basis == basis:
            known = best.get(effort.distance_m)
            if known is None or (effort.time_s, effort.day) < (known.time_s, known.day):
                best[effort.distance_m] = effort
    return Records([best[d] for d in sorted(best)], basis, since)


def profile_view(
    store: Store,
    decision: DecisionFacts,
    descriptive: DescriptiveFacts,
    clock: Clock,
    athlete_id: UUID,
) -> ProfileView:
    with store.transaction() as tx:
        profile = tx.profile(athlete_id)
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
        proposal = None if profile else first_proposal(tx, decision, clock, athlete_id)
        waiting = hidden(tx, athlete_id)
        episodes = list(reversed(tx.overload_episodes(athlete_id)))[:5]
    since = day - timedelta(
        days=max(
            parameters.trend_days + 7,
            parameters.overload_baseline_window_days + parameters.overload_recent_days,
        )
    )
    rest = decision.rest_days(since)
    load = descriptive.load_days(since)
    if waiting.first_day is not None:
        # The series of intervals.icu stop the day before the first run waiting.
        load = [d for d in load if d.day < waiting.first_day]
    days = parameters.trend_days
    return ProfileView(
        profile=profile,
        records=records(decision, waiting.activity_ids),
        resting_hr=trend([(r.day, r.resting_hr) for r in rest], days),
        sleep_s=trend([(r.day, r.sleep_s) for r in rest], days),
        ctl=trend([(d.day, d.ctl) for d in load], days),
        hr_zones=to_five(decision.hr_zone_bounds(), parameters.hr_zone_count),
        proposal=proposal,
        trend_days=days,
        signals=objective_signals(
            [(r.day, r.resting_hr, r.sleep_s) for r in rest], day, parameters
        ),
        observation_only=parameters.overload_observation_only,
        episodes=episodes,
    )


def validate_profile(
    store: Store,
    clock: Clock,
    athlete_id: UUID,
    profile: RunnerProfile,
    s_per_km: int | None,
) -> None:
    """« Valider mon profil » : profile and threshold in one transaction (FR-2)."""
    check(profile)
    if s_per_km is None:
        raise InvalidProfile("THRESHOLD_REQUIRED")
    with store.transaction() as tx:
        if tx.profile(athlete_id) is not None:
            raise ProfileAlreadyValidated()
        tx.save_profile(
            athlete_id, replace(profile, validated_at=clock.now()), clock.now()
        )
        confirm_in(tx, clock, athlete_id, s_per_km, onboarding=True)


def update_profile(
    store: Store, clock: Clock, athlete_id: UUID, profile: RunnerProfile
) -> None:
    """Availability, injuries: saved without validating the profile again (FR-3)."""
    check(profile)
    with store.transaction() as tx:
        current = tx.profile(athlete_id)
        if current is None:
            raise ProfileNotValidated()
        tx.save_profile(
            athlete_id,
            replace(
                profile, validated_at=current.validated_at, nutrition=current.nutrition
            ),
            clock.now(),
        )
