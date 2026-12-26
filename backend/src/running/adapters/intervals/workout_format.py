"""Blocs to intervals.icu workout text, and back (ADR 0003, AD-9).

intervals.icu parses the `description` text into a `workout_doc`. We write the text
and read the `workout_doc`, so a round trip proves intervals.icu understood every Bloc.
"""

from collections.abc import Mapping
from typing import Any

from running.domain.workout import (
    Block,
    HrZones,
    PaceRange,
    Repeat,
    Step,
    StepKind,
    Target,
)


class UnreadableWorkout(ValueError):
    """The workout_doc holds something this app never publishes."""


def to_description(blocks: tuple[Block, ...]) -> str:
    return "\n\n".join(_block_text(block) for block in blocks)


def from_workout_doc(doc: Mapping[str, Any]) -> tuple[Block, ...]:
    return tuple(_read_block(raw) for raw in doc["steps"])


def _block_text(block: Block) -> str:
    if isinstance(block, Repeat):
        return "\n".join(
            [f"{block.count}x", *(_step_line(step) for step in block.steps)]
        )
    return _step_line(block)


def _step_line(step: Step) -> str:
    return f"- {_amount(step)} {_target_text(step.target)} intensity={step.kind}"


def _amount(step: Step) -> str:
    if step.duration_s is not None:
        minutes, seconds = divmod(step.duration_s, 60)
        return f"{minutes}m" if seconds == 0 else f"{step.duration_s}s"
    assert step.distance_m is not None
    km, metres = divmod(step.distance_m, 1000)
    # "m" means minutes in this syntax: metres are written "mtr".
    return f"{km}km" if metres == 0 else f"{step.distance_m}mtr"


def _target_text(target: Target) -> str:
    if isinstance(target, PaceRange):
        return f"{_min_sec(target.low)}-{_min_sec(target.high)}/km Pace"
    if target.first == target.last:
        return f"Z{target.first} HR"
    return f"Z{target.first}-Z{target.last} HR"


def _min_sec(seconds_per_km: int) -> str:
    minutes, seconds = divmod(seconds_per_km, 60)
    return f"{minutes}:{seconds:02d}"


def _read_block(raw: Mapping[str, Any]) -> Block:
    if "reps" in raw:
        return Repeat(
            count=raw["reps"], steps=tuple(_read_step(s) for s in raw["steps"])
        )
    return _read_step(raw)


def _read_step(raw: Mapping[str, Any]) -> Step:
    kind = StepKind(raw["intensity"])
    target = _read_target(raw)
    # A distance step also comes back with an estimated duration: keep the distance.
    if raw.get("distance"):
        return Step(kind=kind, target=target, distance_m=raw["distance"])
    return Step(kind=kind, target=target, duration_s=raw["duration"])


def _read_target(raw: Mapping[str, Any]) -> Target:
    if "pace" in raw:
        pace = raw["pace"]
        if pace.get("units") != "secs/km":
            raise UnreadableWorkout(
                f"pace in {pace.get('units')!r}, expected 'secs/km'"
            )
        return PaceRange(low=pace["start"], high=pace["end"])
    if "hr" in raw:
        hr = raw["hr"]
        if hr.get("units") != "hr_zone":
            raise UnreadableWorkout(
                f"heart rate in {hr.get('units')!r}, expected 'hr_zone'"
            )
        if "value" in hr:
            return HrZones(first=hr["value"], last=hr["value"])
        return HrZones(first=hr["start"], last=hr["end"])
    raise UnreadableWorkout("step has no pace or heart-rate target")
