"""A planned Séance (`workout`) and its Blocs (`step`), as published to the calendar."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from uuid import UUID


class StepKind(StrEnum):
    WARMUP = "warmup"
    ACTIVE = "active"
    RECOVERY = "recovery"
    COOLDOWN = "cooldown"


@dataclass(frozen=True)
class PaceRange:
    """Absolute pace range in seconds per km. `low` is the fast end."""

    low: int
    high: int

    def __post_init__(self) -> None:
        if not 0 < self.low <= self.high:
            raise ValueError("pace range needs 0 < low <= high")


@dataclass(frozen=True)
class HrZones:
    """Heart-rate target: intervals.icu zones `first` to `last` (ADR 0003)."""

    first: int
    last: int

    def __post_init__(self) -> None:
        if not 1 <= self.first <= self.last:
            raise ValueError("heart-rate zones need 1 <= first <= last")


type Target = PaceRange | HrZones


@dataclass(frozen=True)
class Step:
    """One Bloc, measured by time or by distance, never both."""

    kind: StepKind
    target: Target
    duration_s: int | None = None
    distance_m: int | None = None

    def __post_init__(self) -> None:
        if (self.duration_s is None) == (self.distance_m is None):
            raise ValueError("a step has either a duration or a distance")
        amount = self.duration_s if self.duration_s is not None else self.distance_m
        if amount is None or amount <= 0:
            raise ValueError("a step's duration or distance must be positive")


@dataclass(frozen=True)
class Repeat:
    """A group of Blocs run `count` times in a row. Repeats do not nest."""

    count: int
    steps: tuple[Step, ...]

    def __post_init__(self) -> None:
        if self.count < 2:
            raise ValueError("a repeat runs at least twice")
        if not self.steps:
            raise ValueError("a repeat needs at least one step")


type Block = Step | Repeat


@dataclass(frozen=True)
class Workout:
    id: UUID
    day: date
    name: str
    blocks: tuple[Block, ...]

    def __post_init__(self) -> None:
        if not self.blocks:
            raise ValueError("a workout needs at least one block")
