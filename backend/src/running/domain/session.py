"""One deterministic builder per Séance type (AD-9, FR-9, FR-21).

The LLM gives a skeleton per Séance: date, type, volume, intensity reference and a
justification. This builder turns it into Blocs, the same way for a generation, a
manual edit or a request to the AI. Fast Blocs (interval, tempo, threshold, race pace)
target a pace; every other Bloc targets heart rate.
"""

from dataclasses import dataclass
from enum import StrEnum

from running.domain.hr_zones import HrZones as ImportedHrZones
from running.domain.intensity import (
    HrBand,
    IntensityRef,
    PaceBand,
    approx_pace,
    resolve_hr,
    resolve_pace,
)
from running.domain.parameters import Parameters
from running.domain.workout import HrZones, PaceRange, Repeat, Step, StepKind


class SessionType(StrEnum):
    EASY = "easy"  # footing
    LONG = "long"  # sortie longue
    RECOVERY = "recovery"
    TEMPO = "tempo"
    THRESHOLD = "threshold"
    INTERVAL = "interval"  # fractionné
    RACE_PACE = "race_pace"  # allure de course
    RACE = "race"  # l'Épreuve, posée par le code seul (AD-9)


class VolumeUnit(StrEnum):
    METRES = "m"
    SECONDS = "s"


@dataclass(frozen=True)
class Volume:
    """For an easy, long or recovery Séance: the whole run. For a fast one: the fast
    part only; the code adds the warm-up, the recoveries and the cool-down."""

    amount: int
    unit: VolumeUnit

    def __post_init__(self) -> None:
        if self.amount <= 0:
            raise ValueError("a volume must be positive")


# The references each type accepts. A heart-rate type takes a zone; E means zone 2.
ALLOWED_REFS: dict[SessionType, frozenset[IntensityRef]] = {
    SessionType.RECOVERY: frozenset({IntensityRef.Z1}),
    SessionType.EASY: frozenset({IntensityRef.Z1, IntensityRef.Z2, IntensityRef.E}),
    SessionType.LONG: frozenset({IntensityRef.Z2, IntensityRef.E}),
    SessionType.TEMPO: frozenset({IntensityRef.M, IntensityRef.Z3}),
    SessionType.THRESHOLD: frozenset({IntensityRef.T, IntensityRef.Z4}),
    SessionType.INTERVAL: frozenset({IntensityRef.I, IntensityRef.R, IntensityRef.Z5}),
    SessionType.RACE_PACE: frozenset({IntensityRef.GOAL}),
    SessionType.RACE: frozenset({IntensityRef.GOAL}),
}

HR_TYPES = frozenset({SessionType.EASY, SessionType.LONG, SessionType.RECOVERY})

WARMUP_S = 900
COOLDOWN_S = 600
# Fraction length and the jog between fractions, by reference (fixed table, AD-9).
FRACTIONS: dict[IntensityRef, tuple[int, int, int]] = {
    # reference: (metres per fraction, seconds per fraction, recovery seconds)
    IntensityRef.I: (1000, 240, 120),
    IntensityRef.Z5: (1000, 240, 120),
    IntensityRef.R: (400, 75, 90),
}

# Expected sensations, by the Séance's reference (FR-21). Never written by the LLM.
SENSATIONS: dict[IntensityRef, str] = {
    IntensityRef.Z1: "Très facile : tu respires par le nez et tu pourrais continuer "
    "longtemps.",
    IntensityRef.Z2: "Facile : tu dois pouvoir parler en phrases complètes.",
    IntensityRef.E: "Facile : tu dois pouvoir parler en phrases complètes.",
    IntensityRef.Z3: "Soutenu mais contrôlé : tu parles encore en phrases courtes.",
    IntensityRef.M: "Soutenu mais contrôlé : tu parles encore en phrases courtes.",
    IntensityRef.Z4: "Dur mais tenable : quelques mots seulement, une allure que tu "
    "tiendrais environ une heure.",
    IntensityRef.T: "Dur mais tenable : quelques mots seulement, une allure que tu "
    "tiendrais environ une heure.",
    IntensityRef.Z5: "Très dur : impossible de parler, chaque fraction finit "
    "essoufflée, mais tu pourrais en faire une de plus.",
    IntensityRef.I: "Très dur : impossible de parler, chaque fraction finit "
    "essoufflée, mais tu pourrais en faire une de plus.",
    IntensityRef.R: "Rapide et relâché : foulée ample, et une vraie récupération "
    "entre les fractions.",
    IntensityRef.GOAL: "Ton allure de course : concentrée et régulière.",
}

# The purpose of a Séance built or edited by the code, which has no justification.
PURPOSES: dict[SessionType, str] = {
    SessionType.EASY: "Entretenir l'endurance sans ajouter de fatigue.",
    SessionType.LONG: "Construire l'endurance sur la durée.",
    SessionType.RECOVERY: "Récupérer en bougeant, sans rien forcer.",
    SessionType.TEMPO: "Habituer le corps à une allure soutenue et régulière.",
    SessionType.THRESHOLD: "Faire reculer le seuil : tenir plus vite plus longtemps.",
    SessionType.INTERVAL: "Développer la vitesse et la VO2max.",
    SessionType.RACE_PACE: "Ancrer l'allure de ton chrono visé.",
    SessionType.RACE: "Le jour J : courir ton Épreuve à ton allure de course.",
}


@dataclass(frozen=True)
class PlannedStep:
    """A Bloc with its reference and its resolved range: a pace or a heart rate."""

    kind: StepKind
    ref: IntensityRef
    pace: PaceBand | None = None
    hr: HrBand | None = None
    duration_s: int | None = None
    distance_m: int | None = None

    def __post_init__(self) -> None:
        if (self.pace is None) == (self.hr is None):
            raise ValueError("a Bloc has exactly one target")
        if (self.duration_s is None) == (self.distance_m is None):
            raise ValueError("a Bloc has a duration or a distance")


@dataclass(frozen=True)
class PlannedRepeat:
    count: int
    steps: tuple[PlannedStep, ...]


type PlannedBlock = PlannedStep | PlannedRepeat


@dataclass(frozen=True)
class Settings:
    """What a resolution reads (AD-8): pinned threshold, parameters, HR zones and the
    Plan's race pace."""

    threshold_s_per_km: int
    parameters: Parameters
    hr_zones: ImportedHrZones
    goal: PaceBand | None = None


class InvalidSkeleton(ValueError):
    """A Séance of the skeleton the builder refuses; it counts as a failed attempt."""


def build(
    kind: SessionType, volume: Volume, ref: IntensityRef, settings: Settings
) -> tuple[PlannedBlock, ...]:
    if ref not in ALLOWED_REFS[kind]:
        raise InvalidSkeleton(f"{kind} ne prend pas la référence {ref}")
    if kind in HR_TYPES:
        zone = 2 if ref is IntensityRef.E else ref.zone
        assert zone is not None
        return (_hr_step(StepKind.ACTIVE, zone, zone, volume, settings),)
    if kind is SessionType.RACE:
        return (_pace_step(StepKind.ACTIVE, ref, volume, settings),)
    warmup = _hr_step(
        StepKind.WARMUP, 1, 2, Volume(WARMUP_S, VolumeUnit.SECONDS), settings
    )
    cooldown = _hr_step(
        StepKind.COOLDOWN, 1, 1, Volume(COOLDOWN_S, VolumeUnit.SECONDS), settings
    )
    if kind is SessionType.INTERVAL:
        return (warmup, _fractions(ref, volume, settings), cooldown)
    return (warmup, _pace_step(StepKind.ACTIVE, ref, volume, settings), cooldown)


def _fractions(ref: IntensityRef, volume: Volume, settings: Settings) -> PlannedRepeat:
    metres, seconds, recovery_s = FRACTIONS[ref]
    one = metres if volume.unit is VolumeUnit.METRES else seconds
    count = max(2, round(volume.amount / one))
    fast = _pace_step(StepKind.ACTIVE, ref, Volume(one, volume.unit), settings)
    jog = _hr_step(
        StepKind.RECOVERY, 1, 1, Volume(recovery_s, VolumeUnit.SECONDS), settings
    )
    return PlannedRepeat(count=count, steps=(fast, jog))


def _amount(volume: Volume) -> dict[str, int]:
    if volume.unit is VolumeUnit.METRES:
        return {"distance_m": volume.amount}
    return {"duration_s": volume.amount}


def _pace_step(
    kind: StepKind, ref: IntensityRef, volume: Volume, settings: Settings
) -> PlannedStep:
    pace = resolve_pace(
        ref, settings.threshold_s_per_km, settings.parameters, settings.goal
    )
    return PlannedStep(kind=kind, ref=ref, pace=pace, **_amount(volume))


def _hr_step(
    kind: StepKind, first: int, last: int, volume: Volume, settings: Settings
) -> PlannedStep:
    hr = resolve_hr(first, last, settings.hr_zones)
    ref = IntensityRef(f"Z{last}")
    return PlannedStep(kind=kind, ref=ref, hr=hr, **_amount(volume))


# --- what the code derives from the Blocs ---------------------------------------


def step_pace(step: PlannedStep, settings: Settings) -> float:
    """The pace a Bloc is run at, in s/km: its target, or « ≈ » for heart rate."""
    if step.pace is not None:
        return step.pace.middle
    assert step.hr is not None
    zones = range(step.hr.first_zone, step.hr.last_zone + 1)
    paces = [
        approx_pace(z, settings.threshold_s_per_km, settings.parameters).middle
        for z in zones
    ]
    return sum(paces) / len(paces)


def _steps(blocks: tuple[PlannedBlock, ...]) -> list[tuple[int, PlannedStep]]:
    out: list[tuple[int, PlannedStep]] = []
    for block in blocks:
        if isinstance(block, PlannedRepeat):
            out.extend((block.count, step) for step in block.steps)
        else:
            out.append((1, block))
    return out


def planned_distance_m(blocks: tuple[PlannedBlock, ...], settings: Settings) -> int:
    """Planned distance: metres of distance Blocs, plus time Blocs at their pace."""
    total = 0.0
    for count, step in _steps(blocks):
        if step.distance_m is not None:
            total += count * step.distance_m
        else:
            assert step.duration_s is not None
            total += count * step.duration_s * 1000 / step_pace(step, settings)
    return round(total)


def planned_duration_s(blocks: tuple[PlannedBlock, ...], settings: Settings) -> int:
    """Planned duration, computed by the code (FR-21)."""
    total = 0.0
    for count, step in _steps(blocks):
        if step.duration_s is not None:
            total += count * step.duration_s
        else:
            assert step.distance_m is not None
            total += count * step.distance_m * step_pace(step, settings) / 1000
    return round(total)


def time_by_ref(
    blocks: tuple[PlannedBlock, ...], settings: Settings
) -> dict[IntensityRef, int]:
    """Seconds planned per reference, for the intensity bands (story 3.3)."""
    out: dict[IntensityRef, int] = {}
    for count, step in _steps(blocks):
        if step.duration_s is not None:
            seconds = step.duration_s
        else:
            assert step.distance_m is not None
            seconds = round(step.distance_m * step_pace(step, settings) / 1000)
        out[step.ref] = out.get(step.ref, 0) + count * seconds
    return out


# --- to the calendar --------------------------------------------------------------


TITLES: dict[SessionType, str] = {
    SessionType.EASY: "Footing",
    SessionType.LONG: "Sortie longue",
    SessionType.RECOVERY: "Récupération",
    SessionType.TEMPO: "Tempo",
    SessionType.THRESHOLD: "Seuil",
    SessionType.INTERVAL: "Fractionné",
    SessionType.RACE_PACE: "Allure de course",
    SessionType.RACE: "Épreuve",
}


def _amount_text(metres: int | None, seconds: int | None) -> str:
    if metres is not None:
        if metres < 1000:
            return f"{metres} m"
        return f"{metres / 1000:.1f}".removesuffix(".0").replace(".", ",") + " km"
    assert seconds is not None
    return f"{round(seconds / 60)} min"


def title(kind: SessionType, volume: Volume, blocks: tuple[PlannedBlock, ...]) -> str:
    """The Séance name the watch and the app show: « Fractionné 5 × 1000 m »."""
    repeat = next((b for b in blocks if isinstance(b, PlannedRepeat)), None)
    if repeat is not None:
        fast = repeat.steps[0]
        part = _amount_text(fast.distance_m, fast.duration_s)
        return f"{TITLES[kind]} {repeat.count} × {part}"
    metres = volume.amount if volume.unit is VolumeUnit.METRES else None
    seconds = volume.amount if volume.unit is VolumeUnit.SECONDS else None
    return f"{TITLES[kind]} {_amount_text(metres, seconds)}"


def to_published(blocks: tuple[PlannedBlock, ...]) -> tuple[Step | Repeat, ...]:
    """Blocs as published: pace in absolute s/km, heart rate in intervals.icu zones
    (AD-8, ADR 0003)."""
    return tuple(
        Repeat(block.count, tuple(_published(s) for s in block.steps))
        if isinstance(block, PlannedRepeat)
        else _published(block)
        for block in blocks
    )


def _published(step: PlannedStep) -> Step:
    if step.pace is not None:
        target: PaceRange | HrZones = PaceRange(step.pace.low, step.pace.high)
    else:
        assert step.hr is not None
        target = HrZones(step.hr.first_zone, step.hr.last_zone)
    return Step(
        kind=step.kind,
        target=target,
        duration_s=step.duration_s,
        distance_m=step.distance_m,
    )
