"""A Séance and its Blocs (AD-9, FR-9, FR-21).

The LLM writes each Séance's structure: its Blocs, each with a reference, a duration
or a distance, and repetitions (Badr, 2026-12-31). The code checks it, then resolves
each reference into a range: the work of a fast type (interval, tempo, threshold,
race pace) targets a pace, every other Bloc targets heart rate. The code builds alone
only a plain structure: the Épreuve, a type changed by hand without the AI, an
Ajustement into a footing.
"""

from dataclasses import dataclass, replace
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
    HILLS = "hills"  # côtes, guidées à la FC
    STRIDES = "strides"  # footing avec lignes droites
    TEST = "test"  # séance test, pour recaler le seuil à la main
    RACE = "race"  # l'Épreuve, posée par le code seul (AD-9)


class SessionFormat(StrEnum):
    """The shape the LLM gives a Séance inside its type (Badr, 2027-01-01): a name
    and a few kinds it fits; the structure itself stays the LLM's."""

    CLASSIC = "classic"
    SHORT_INTERVALS = "short_intervals"  # VMA courte : 30/30, 10 × 400 m
    LONG_INTERVALS = "long_intervals"  # VMA longue : 5 × 1000 m
    CRUISE_INTERVALS = "cruise_intervals"  # seuil fractionné : 3 × 10 min
    PYRAMID = "pyramid"
    FARTLEK = "fartlek"
    PROGRESSION = "progression"
    FAST_FINISH = "fast_finish"  # sortie longue avec fin rapide
    LONG_RACE_PACE = "long_race_pace"  # sortie longue avec blocs à allure course
    REPETITIONS = "repetitions"  # R de Daniels


class VolumeUnit(StrEnum):
    METRES = "m"
    SECONDS = "s"


@dataclass(frozen=True)
class Volume:
    """The work of a Séance: for an easy, long or recovery one its whole active part;
    for a fast one the work at its reference only (see `main_volume`)."""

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
    SessionType.HILLS: frozenset({IntensityRef.Z4, IntensityRef.Z5}),
    SessionType.STRIDES: frozenset({IntensityRef.Z2, IntensityRef.E}),
    SessionType.TEST: frozenset({IntensityRef.T, IntensityRef.I}),
    SessionType.RACE: frozenset({IntensityRef.GOAL}),
}

# Work a type may hold besides its own reference and the easy ones: the slower steps
# of a progression or a pyramid, the fast finish of a long run, the strides.
EXTRA_REFS: dict[SessionType, frozenset[IntensityRef]] = {
    SessionType.THRESHOLD: frozenset({IntensityRef.M, IntensityRef.Z3}),
    SessionType.INTERVAL: frozenset(
        {IntensityRef.M, IntensityRef.Z3, IntensityRef.T, IntensityRef.Z4}
    ),
    SessionType.LONG: frozenset({IntensityRef.M, IntensityRef.Z3, IntensityRef.GOAL}),
    SessionType.STRIDES: frozenset({IntensityRef.R}),
}

# Zone work in these types targets heart rate, never an approximate pace.
HR_TYPES = frozenset(
    {
        SessionType.EASY,
        SessionType.LONG,
        SessionType.RECOVERY,
        SessionType.HILLS,
        SessionType.STRIDES,
    }
)
# Types whose whole active part is their work (their volume).
WHOLE_TYPES = frozenset(
    {SessionType.EASY, SessionType.LONG, SessionType.RECOVERY, SessionType.RACE}
)

FORMAT_KINDS: dict[SessionFormat, frozenset[SessionType]] = {
    SessionFormat.SHORT_INTERVALS: frozenset({SessionType.INTERVAL}),
    SessionFormat.LONG_INTERVALS: frozenset({SessionType.INTERVAL}),
    SessionFormat.REPETITIONS: frozenset({SessionType.INTERVAL}),
    SessionFormat.CRUISE_INTERVALS: frozenset({SessionType.THRESHOLD}),
    SessionFormat.PYRAMID: frozenset({SessionType.INTERVAL, SessionType.THRESHOLD}),
    SessionFormat.FARTLEK: frozenset(
        {SessionType.TEMPO, SessionType.THRESHOLD, SessionType.INTERVAL}
    ),
    SessionFormat.PROGRESSION: frozenset(
        {SessionType.TEMPO, SessionType.THRESHOLD, SessionType.RACE_PACE}
    ),
    SessionFormat.FAST_FINISH: frozenset({SessionType.LONG}),
    SessionFormat.LONG_RACE_PACE: frozenset({SessionType.LONG}),
}

FORMAT_TITLES: dict[SessionFormat, str] = {
    SessionFormat.SHORT_INTERVALS: "VMA courte",
    SessionFormat.LONG_INTERVALS: "VMA longue",
    SessionFormat.CRUISE_INTERVALS: "Seuil fractionné",
    SessionFormat.PYRAMID: "Pyramide",
    SessionFormat.FARTLEK: "Fartlek",
    SessionFormat.PROGRESSION: "Sortie progressive",
    SessionFormat.FAST_FINISH: "Sortie longue, fin rapide",
    SessionFormat.LONG_RACE_PACE: "Sortie longue, allure course",
    SessionFormat.REPETITIONS: "Répétitions",
}

# Strides: short, relaxed, out of the intensity bands (Badr, 2027-01-01).
STRIDE_MAX_S = 30
STRIDE_MAX_M = 200
STRIDES_MAX = 12
# Hills: efforts timed, never measured by pace on a slope.
HILL_S = (10, 180)
# A test: one effort, from a 5-minute VMA test to a 30-minute or 5 km trial.
TEST_S = (300, 1800)
TEST_M = (1000, 5000)


def fits(fmt: SessionFormat | None, kind: SessionType) -> bool:
    """Whether a format goes with a type; no format or « classic » fits any."""
    return fmt in (None, SessionFormat.CLASSIC) or kind in FORMAT_KINDS[fmt]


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

# Where a type asks for its own words, whatever its reference.
KIND_SENSATIONS: dict[SessionType, str] = {
    SessionType.HILLS: "Dur en montée, le cardio monte : pousse sur l'avant-pied, "
    "lève les genoux, et redescends en trottinant.",
    SessionType.TEST: "À fond mais régulier : pars un peu en dessous, finis vidé. "
    "Tu recaleras ton seuil avec le résultat.",
    SessionType.STRIDES: "Facile, avec des accélérations courtes et relâchées : "
    "vite, jamais à fond.",
}


def sensations(kind: SessionType, ref: IntensityRef) -> str:
    return KIND_SENSATIONS.get(kind) or SENSATIONS[ref]


# The purpose of a Séance built or edited by the code, which has no justification.
PURPOSES: dict[SessionType, str] = {
    SessionType.EASY: "Entretenir l'endurance sans ajouter de fatigue.",
    SessionType.LONG: "Construire l'endurance sur la durée.",
    SessionType.RECOVERY: "Récupérer en bougeant, sans rien forcer.",
    SessionType.TEMPO: "Habituer le corps à une allure soutenue et régulière.",
    SessionType.THRESHOLD: "Faire reculer le seuil : tenir plus vite plus longtemps.",
    SessionType.INTERVAL: "Développer la vitesse et la VO2max.",
    SessionType.RACE_PACE: "Ancrer l'allure de ton chrono visé.",
    SessionType.HILLS: "Gagner en force et en foulée, avec peu de chocs.",
    SessionType.STRIDES: "Garder de la vélocité sans ajouter de fatigue.",
    SessionType.TEST: "Mesurer ta forme pour recaler ton seuil.",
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
    """A Séance the code refuses; for the LLM it counts as a failed attempt."""


# What the LLM writes for a Séance: its Blocs in references (AD-9, revised by Badr on
# 2026-12-31). The code checks them, then only resolves each reference into a pace or
# heart-rate range; it no longer decides the structure.
EASY_REFS = frozenset({IntensityRef.Z1, IntensityRef.Z2, IntensityRef.E})
MAX_REPEAT = 30
MAX_STEPS = 40
MAX_EASE_S = 1800  # a warm-up or a cool-down: 30 min at most
MAX_EASE_M = 6000
STEP_S = (10, 6 * 3600)
STEP_M = (50, 60_000)


@dataclass(frozen=True)
class DraftStep:
    kind: StepKind
    ref: IntensityRef
    amount: int
    unit: VolumeUnit


@dataclass(frozen=True)
class DraftBlock:
    count: int  # 1: a single Bloc; more: a repetition of its steps
    steps: tuple[DraftStep, ...]


def standard(
    kind: SessionType, volume: Volume, ref: IntensityRef
) -> tuple[DraftBlock, ...]:
    """The plain structure the code gives a Séance it builds alone: the Épreuve, a
    type changed by hand without the AI, an Ajustement into a footing."""
    if ref not in ALLOWED_REFS[kind]:
        raise InvalidSkeleton(f"{kind} ne prend pas la référence {ref}")
    main = DraftStep(StepKind.ACTIVE, ref, volume.amount, volume.unit)
    jog = DraftStep(StepKind.RECOVERY, IntensityRef.Z1, 60, VolumeUnit.SECONDS)
    if kind is SessionType.STRIDES:
        stride = DraftStep(StepKind.ACTIVE, IntensityRef.R, 20, VolumeUnit.SECONDS)
        return (DraftBlock(1, (main,)), DraftBlock(6, (stride, jog)))
    if kind in WHOLE_TYPES or kind in HR_TYPES - {SessionType.HILLS}:
        return (DraftBlock(1, (main,)),)
    warmup = DraftStep(StepKind.WARMUP, IntensityRef.Z2, WARMUP_S, VolumeUnit.SECONDS)
    cooldown = DraftStep(
        StepKind.COOLDOWN, IntensityRef.Z1, COOLDOWN_S, VolumeUnit.SECONDS
    )
    if kind is SessionType.HILLS:
        one = 60 if volume.unit is VolumeUnit.SECONDS else 250
        hill = DraftStep(StepKind.ACTIVE, ref, one, volume.unit)
        down = DraftStep(StepKind.RECOVERY, IntensityRef.Z1, 90, VolumeUnit.SECONDS)
        return (
            DraftBlock(1, (warmup,)),
            DraftBlock(max(2, round(volume.amount / one)), (hill, down)),
            DraftBlock(1, (cooldown,)),
        )
    if kind is SessionType.INTERVAL:
        metres, seconds, recovery_s = FRACTIONS[ref]
        one = metres if volume.unit is VolumeUnit.METRES else seconds
        fast = DraftStep(StepKind.ACTIVE, ref, one, volume.unit)
        jog = DraftStep(
            StepKind.RECOVERY, IntensityRef.Z1, recovery_s, VolumeUnit.SECONDS
        )
        count = max(2, round(volume.amount / one))
        return (
            DraftBlock(1, (warmup,)),
            DraftBlock(count, (fast, jog)),
            DraftBlock(1, (cooldown,)),
        )
    return (
        DraftBlock(1, (warmup,)),
        DraftBlock(1, (main,)),
        DraftBlock(1, (cooldown,)),
    )


def check_structure(kind: SessionType, drafts: tuple[DraftBlock, ...]) -> None:
    """What the code accepts of a structure written by the LLM: each Bloc in a sane
    range, easy references outside the work, and work that matches the type."""
    if kind is SessionType.RACE:
        raise InvalidSkeleton("l'Épreuve est posée par l'app")
    if not drafts:
        raise InvalidSkeleton(f"{kind} sans aucun bloc")
    steps = [s for b in drafts for s in b.steps]
    if len(steps) > MAX_STEPS:
        raise InvalidSkeleton(f"{kind} : {len(steps)} blocs, {MAX_STEPS} au plus")
    for b in drafts:
        if not b.steps or not 1 <= b.count <= MAX_REPEAT:
            raise InvalidSkeleton(
                f"{kind} : une répétition va de 1 à {MAX_REPEAT} fois, avec au "
                "moins un bloc"
            )
    allowed = ALLOWED_REFS[kind] | EXTRA_REFS.get(kind, frozenset()) | EASY_REFS
    for s in steps:
        low, high = STEP_S if s.unit is VolumeUnit.SECONDS else STEP_M
        if not low <= s.amount <= high:
            raise InvalidSkeleton(
                f"{kind} : bloc de {s.amount} {s.unit}, entre {low} et {high}"
            )
        if s.kind is StepKind.ACTIVE:
            if s.ref not in allowed:
                raise InvalidSkeleton(f"{kind} ne prend pas la référence {s.ref}")
            continue
        if s.ref not in EASY_REFS:
            raise InvalidSkeleton(
                f"{kind} : {s.kind} en {s.ref}, seulement Z1, Z2 ou E hors du travail"
            )
        if s.kind in (StepKind.WARMUP, StepKind.COOLDOWN):
            most = MAX_EASE_S if s.unit is VolumeUnit.SECONDS else MAX_EASE_M
            if s.amount > most:
                raise InvalidSkeleton(
                    f"{kind} : {s.kind} de {s.amount} {s.unit}, trop long"
                )
    if not any(
        s.kind is StepKind.ACTIVE and s.ref in ALLOWED_REFS[kind] for s in steps
    ):
        refs = ", ".join(sorted(r.value for r in ALLOWED_REFS[kind]))
        raise InvalidSkeleton(f"{kind} sans bloc de travail en {refs}")
    _check_kind(kind, drafts)


def check_format(kind: SessionType, fmt: SessionFormat) -> None:
    if not fits(fmt, kind):
        kinds = ", ".join(sorted(k.value for k in FORMAT_KINDS[fmt]))
        raise InvalidSkeleton(f"le format {fmt} va avec {kinds}, pas {kind}")


def _check_kind(kind: SessionType, drafts: tuple[DraftBlock, ...]) -> None:
    """What hills, strides and a test add to the common checks."""
    work = [
        (b.count, s)
        for b in drafts
        for s in b.steps
        if s.kind is StepKind.ACTIVE and s.ref not in EASY_REFS
    ]
    if kind is SessionType.HILLS:
        for _, s in work:
            if (
                s.unit is not VolumeUnit.SECONDS
                or not HILL_S[0] <= s.amount <= HILL_S[1]
            ):
                raise InvalidSkeleton(
                    f"côtes : chaque côte se court en {HILL_S[0]} à {HILL_S[1]} s "
                    "(en secondes, jamais en mètres)"
                )
    if kind is SessionType.STRIDES:
        for _, s in work:
            most = STRIDE_MAX_S if s.unit is VolumeUnit.SECONDS else STRIDE_MAX_M
            if s.amount > most:
                raise InvalidSkeleton(
                    f"lignes droites : {STRIDE_MAX_S} s ou {STRIDE_MAX_M} m au plus "
                    "chacune"
                )
        if sum(n for n, _ in work) > STRIDES_MAX:
            raise InvalidSkeleton(f"lignes droites : {STRIDES_MAX} au plus")
    if kind is SessionType.TEST:
        if len(work) != 1 or work[0][0] != 1:
            raise InvalidSkeleton("test : un seul effort, sans répétition")
        s = work[0][1]
        low, high = TEST_S if s.unit is VolumeUnit.SECONDS else TEST_M
        if not low <= s.amount <= high:
            raise InvalidSkeleton(
                f"test : un effort de {TEST_S[0] // 60} à {TEST_S[1] // 60} min "
                f"ou de {TEST_M[0] // 1000} à {TEST_M[1] // 1000} km"
            )


def resolve(
    kind: SessionType, drafts: tuple[DraftBlock, ...], settings: Settings
) -> tuple[PlannedBlock, ...]:
    """The translation only: each reference into its range from the pinned threshold,
    the HR zones and the race pace (AD-8). Work in a fast type targets a pace; any
    other Bloc targets heart rate, from zone 1 up to its own outside the work."""
    out: list[PlannedBlock] = []
    for b in drafts:
        steps = tuple(_resolved(kind, s, settings) for s in b.steps)
        if b.count == 1:
            out.extend(steps)
        else:
            out.append(PlannedRepeat(count=b.count, steps=steps))
    return tuple(out)


def _resolved(kind: SessionType, s: DraftStep, settings: Settings) -> PlannedStep:
    volume = Volume(s.amount, s.unit)
    hr_zone = s.ref.zone is not None and kind in HR_TYPES
    if s.kind is StepKind.ACTIVE and s.ref not in EASY_REFS and not hr_zone:
        return _pace_step(s.kind, s.ref, volume, settings)
    zone = 2 if s.ref is IntensityRef.E else s.ref.zone
    assert zone is not None
    first = zone if s.kind is StepKind.ACTIVE else 1
    return _hr_step(s.kind, first, zone, volume, settings)


def build(
    kind: SessionType, volume: Volume, ref: IntensityRef, settings: Settings
) -> tuple[PlannedBlock, ...]:
    """A Séance in the plain structure of `standard`."""
    return resolve(kind, standard(kind, volume, ref), settings)


def drafts_of(blocks: tuple[PlannedBlock, ...]) -> tuple[DraftBlock, ...]:
    """Blocs back into references: to show them to the LLM, or to resolve them again
    when the threshold or the race pace changes."""

    def one(s: PlannedStep) -> DraftStep:
        if s.distance_m is not None:
            return DraftStep(s.kind, s.ref, s.distance_m, VolumeUnit.METRES)
        assert s.duration_s is not None
        return DraftStep(s.kind, s.ref, s.duration_s, VolumeUnit.SECONDS)

    return tuple(
        DraftBlock(b.count, tuple(one(s) for s in b.steps))
        if isinstance(b, PlannedRepeat)
        else DraftBlock(1, (one(b),))
        for b in blocks
    )


def re_resolved(
    kind: SessionType, blocks: tuple[PlannedBlock, ...], settings: Settings
) -> tuple[PlannedBlock, ...]:
    """The same structure with its ranges resolved again (a new threshold, Mode
    Reprise): the code never rebuilds what the LLM wrote."""
    return resolve(kind, drafts_of(blocks), settings)


def main_ref(kind: SessionType, blocks: tuple[PlannedBlock, ...]) -> IntensityRef:
    """The reference the type is named for: its work."""
    for _, s in _steps(blocks):
        if s.kind is StepKind.ACTIVE and s.ref in ALLOWED_REFS[kind]:
            return s.ref
    if kind in WHOLE_TYPES or kind is SessionType.STRIDES:
        return min(ALLOWED_REFS[kind], key=lambda r: r.value)
    raise InvalidSkeleton(f"{kind} sans bloc de travail")


def _is_main(kind: SessionType, s: PlannedStep, ref: IntensityRef) -> bool:
    if s.kind is not StepKind.ACTIVE:
        return False
    if kind in WHOLE_TYPES:
        return True
    if kind is SessionType.STRIDES:
        return s.ref in EASY_REFS
    return s.ref is ref


def main_volume(
    kind: SessionType, blocks: tuple[PlannedBlock, ...], settings: Settings
) -> Volume:
    """For an easy, long or recovery Séance its work; for a fast one the work at its
    reference. In the unit of that work, converted at its pace when units mix."""
    ref = main_ref(kind, blocks)
    main = [(n, s) for n, s in _steps(blocks) if _is_main(kind, s, ref)]
    if all(s.distance_m is not None for _, s in main):
        return Volume(sum(n * (s.distance_m or 0) for n, s in main), VolumeUnit.METRES)
    if all(s.duration_s is not None for _, s in main):
        return Volume(sum(n * (s.duration_s or 0) for n, s in main), VolumeUnit.SECONDS)
    total = 0.0
    for n, s in main:
        total += n * (
            s.distance_m or (s.duration_s or 0) * 1000 / step_pace(s, settings)
        )
    return Volume(round(total), VolumeUnit.METRES)


def rescale(
    kind: SessionType,
    blocks: tuple[PlannedBlock, ...],
    volume: Volume,
    settings: Settings,
) -> tuple[PlannedBlock, ...]:
    """The same structure for another volume of work, without the AI: fewer or more
    repetitions, a shorter or longer work Bloc; warm-up, recoveries and cool-down
    stay."""
    ref = main_ref(kind, blocks)
    current = main_volume(kind, blocks, settings)
    wanted = float(volume.amount)
    if volume.unit is not current.unit:
        pace = next(
            step_pace(s, settings) for _, s in _steps(blocks) if _is_main(kind, s, ref)
        )
        wanted = (
            wanted * 1000 / pace
            if volume.unit is VolumeUnit.SECONDS
            else wanted * pace / 1000
        )
    factor = wanted / current.amount

    def scaled(s: PlannedStep) -> PlannedStep:
        if not _is_main(kind, s, ref):
            return s
        if s.distance_m is not None:
            return replace(
                s, distance_m=max(STEP_M[0], round(s.distance_m * factor / 100) * 100)
            )
        assert s.duration_s is not None
        return replace(
            s, duration_s=max(STEP_S[0], round(s.duration_s * factor / 10) * 10)
        )

    out: list[PlannedBlock] = []
    for b in blocks:
        if isinstance(b, PlannedRepeat):
            if any(_is_main(kind, s, ref) for s in b.steps):
                count = max(1, min(MAX_REPEAT, round(b.count * factor)))
                if count == 1:  # a repetition runs at least twice: its steps alone
                    out.extend(b.steps)
                else:
                    out.append(replace(b, count=count))
            else:
                out.append(b)
        else:
            out.append(scaled(b))
    return tuple(out)


def with_ref(
    kind: SessionType,
    blocks: tuple[PlannedBlock, ...],
    ref: IntensityRef,
    settings: Settings,
) -> tuple[PlannedBlock, ...]:
    """The same structure with its work at another reference of the type."""
    if ref not in ALLOWED_REFS[kind]:
        raise InvalidSkeleton(f"{kind} ne prend pas la référence {ref}")
    old = main_ref(kind, blocks)
    drafts = tuple(
        replace(
            b,
            steps=tuple(
                replace(s, ref=ref)
                if s.kind is StepKind.ACTIVE
                and (
                    s.ref is old
                    or (
                        kind in WHOLE_TYPES | {SessionType.STRIDES}
                        and s.ref in EASY_REFS
                    )
                )
                else s
                for s in b.steps
            ),
        )
        for b in drafts_of(blocks)
    )
    return resolve(kind, drafts, settings)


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


def band_time(
    kind: SessionType, blocks: tuple[PlannedBlock, ...], settings: Settings
) -> dict[IntensityRef, int]:
    """`time_by_ref` as the intensity bands count it: strides run as easy time, and a
    test is left out, being a measure rather than training (Badr, 2027-01-01)."""
    if kind is SessionType.TEST:
        ref = main_ref(kind, blocks)
        kept = tuple(
            b
            for b in blocks
            if not (isinstance(b, PlannedStep) and _is_main(kind, b, ref))
        )
        return time_by_ref(kept, settings) if kept else {}
    out = time_by_ref(blocks, settings)
    if kind is SessionType.STRIDES and IntensityRef.R in out:
        out[IntensityRef.E] = out.get(IntensityRef.E, 0) + out.pop(IntensityRef.R)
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
    SessionType.HILLS: "Côtes",
    SessionType.STRIDES: "Footing + lignes droites",
    SessionType.TEST: "Test",
    SessionType.RACE: "Épreuve",
}


def _amount_text(metres: int | None, seconds: int | None) -> str:
    if metres is not None:
        if metres < 1000:
            return f"{metres} m"
        return f"{metres / 1000:.1f}".removesuffix(".0").replace(".", ",") + " km"
    assert seconds is not None
    if seconds < 90:  # a hill, a stride, a 30/30
        return f"{seconds} s"
    minutes, rest = divmod(seconds, 60)
    if rest and seconds < 600:  # a fraction to the second, « 1 min 30 »
        return f"{minutes} min {rest:02d}"
    return f"{round(seconds / 60)} min"


def title(
    kind: SessionType,
    volume: Volume,
    blocks: tuple[PlannedBlock, ...],
    fmt: SessionFormat | None = None,
) -> str:
    """The Séance name the watch and the app show: « Fractionné 5 × 1000 m », or its
    format's name when it has one: « Pyramide 3,2 km »."""
    name = (
        FORMAT_TITLES[fmt]
        if fmt is not None and fmt is not SessionFormat.CLASSIC
        else TITLES[kind]
    )
    if kind is SessionType.STRIDES:
        metres = volume.amount if volume.unit is VolumeUnit.METRES else None
        seconds = volume.amount if volume.unit is VolumeUnit.SECONDS else None
        return f"{name} {_amount_text(metres, seconds)}"
    if fmt in (SessionFormat.PYRAMID, SessionFormat.FARTLEK, SessionFormat.PROGRESSION):
        metres = volume.amount if volume.unit is VolumeUnit.METRES else None
        seconds = volume.amount if volume.unit is VolumeUnit.SECONDS else None
        return f"{name} {_amount_text(metres, seconds)}"
    repeat = next((b for b in blocks if isinstance(b, PlannedRepeat)), None)
    if repeat is not None:
        fast = next(
            (s for s in repeat.steps if s.kind is StepKind.ACTIVE), repeat.steps[0]
        )
        part = _amount_text(fast.distance_m, fast.duration_s)
        return f"{name} {repeat.count} × {part}"
    metres = volume.amount if volume.unit is VolumeUnit.METRES else None
    seconds = volume.amount if volume.unit is VolumeUnit.SECONDS else None
    return f"{name} {_amount_text(metres, seconds)}"


def to_published(blocks: tuple[PlannedBlock, ...]) -> tuple[Step | Repeat, ...]:
    """Blocs as published: pace in absolute s/km, heart rate in intervals.icu zones
    (AD-8, ADR 0003)."""
    out: list[Step | Repeat] = []
    for block in blocks:
        if isinstance(block, PlannedStep):
            out.append(_published(block))
        elif block.count == 1:  # kept by an edit made before 2027-01-01
            out.extend(_published(s) for s in block.steps)
        else:
            out.append(Repeat(block.count, tuple(_published(s) for s in block.steps)))
    return tuple(out)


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
