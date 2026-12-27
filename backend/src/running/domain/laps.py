"""A run's laps, read against the Blocs of the Séance it was run from (FR11)."""

from dataclasses import dataclass

from running.domain.workout import Block, Repeat, Step

# How far a lap may drift from its Bloc and still be that Bloc: watches close a
# distance lap a few metres late, and a time lap within a second or two.
TIME_SLACK_S, TIME_SLACK_RATIO = 5, 0.05
DISTANCE_SLACK_M, DISTANCE_SLACK_RATIO = 20, 0.03


@dataclass(frozen=True)
class Lap:
    moving_time_s: int
    distance_m: float
    average_hr: int | None = None
    gap_s_per_km: int | None = None

    @property
    def pace_s_per_km(self) -> int | None:
        if self.distance_m <= 0:
            return None
        return round(self.moving_time_s * 1000 / self.distance_m)


def flatten(blocks: tuple[Block, ...]) -> tuple[Step, ...]:
    """The Blocs in the order they are run, each repeat written out."""
    steps: list[Step] = []
    for block in blocks:
        if isinstance(block, Repeat):
            steps.extend(block.steps * block.count)
        else:
            steps.append(block)
    return tuple(steps)


def fits(step: Step, lap: Lap) -> bool:
    if step.duration_s is not None:
        slack = max(TIME_SLACK_S, step.duration_s * TIME_SLACK_RATIO)
        return abs(lap.moving_time_s - step.duration_s) <= slack
    assert step.distance_m is not None
    slack = max(DISTANCE_SLACK_M, step.distance_m * DISTANCE_SLACK_RATIO)
    return abs(lap.distance_m - step.distance_m) <= slack


def pair(blocks: tuple[Block, ...], laps: list[Lap]) -> list[tuple[Step, Lap]] | None:
    """Each lap with its Bloc, or None when the laps do not follow the Blocs."""
    steps = flatten(blocks)
    if len(steps) != len(laps):
        return None
    pairs = list(zip(steps, laps, strict=True))
    return pairs if all(fits(step, lap) for step, lap in pairs) else None
