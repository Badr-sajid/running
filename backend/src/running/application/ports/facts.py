"""Reading gold (AD-2, AD-26): two families, decision facts and descriptive facts.

A decision use case (threshold, guardrails, compliance, overload…) only receives
DecisionFacts. Descriptive facts (load, CTL, Form, temperature) are for display and
for the LLM as labelled context, never for a decision. tests/unit/test_fact_usage.py
checks that no decision use case reads them.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, Protocol

from running.domain.compliance import RunLap
from running.domain.run_chart import RunSeries

type Basis = Literal["real", "gap"]


@dataclass(frozen=True)
class BestEffort:
    icu_activity_id: str
    day: date
    distance_m: int
    time_s: int
    basis: Basis


@dataclass(frozen=True)
class RestDay:
    day: date
    resting_hr: int | None
    sleep_s: int | None


@dataclass(frozen=True)
class LoadDay:
    day: date
    load: int | None
    ctl: float | None
    form: float | None


@dataclass(frozen=True)
class RunDay:
    """A run already done, for the guards and the stop check (AD-12, FR-24)."""

    day: date
    distance_m: int


@dataclass(frozen=True)
class ReceivedRun:
    icu_activity_id: str
    started_at: datetime  # local wall time of the run, as intervals.icu gives it
    distance_m: int
    moving_time_s: int


@dataclass(frozen=True)
class RunSummary:
    """A run as intervals.icu measured it (gold_run)."""

    icu_activity_id: str
    started_at: datetime
    distance_m: int
    moving_time_s: int
    average_hr: int | None
    gap_s_per_km: int | None
    gap_model: str | None


class DecisionFacts(Protocol):
    def best_efforts(self, since: date) -> list[BestEffort]: ...

    def streams_cover_since(self) -> date | None:
        """Day of the oldest run whose streams are in the lake."""
        ...

    def rest_days(self, since: date) -> list[RestDay]: ...

    def hr_zone_bounds(self) -> tuple[int, ...]:
        """Upper bounds of the run HR zones of intervals.icu, in bpm."""
        ...

    def latest_run(self) -> ReceivedRun | None: ...

    def runs(self, since: date) -> list[RunDay]:
        """Runs from `since` on, deleted ones left out, oldest first."""
        ...

    def activity_ids(self, oldest: date, newest: date) -> set[str]:
        """Ids of the activities of these days still present in intervals.icu."""
        ...

    def run(self, icu_activity_id: str) -> RunSummary | None: ...

    def run_summaries(self, since: date) -> list[RunSummary]:
        """Runs from `since` on, deleted ones left out, oldest first."""
        ...

    def series(self, icu_activity_id: str) -> RunSeries | None:
        """The streams of the run, for its graph (story 4.17)."""
        ...

    def laps(self, icu_activity_id: str) -> list[RunLap]:
        """The laps in order, each with its slice of HR and time samples."""
        ...

    def received_runs(self, since: datetime) -> list[ReceivedRun]:
        """Runs started from `since` on (local wall time), deleted ones left out,
        oldest first: the ones eligible for an attachment (AD-15, AD-22)."""
        ...


class DescriptiveFacts(Protocol):
    def load_days(self, since: date) -> list[LoadDay]: ...

    def temperature_c(self, icu_activity_id: str) -> float | None:
        """Shown as context, never used to decide (AD-26)."""
        ...
