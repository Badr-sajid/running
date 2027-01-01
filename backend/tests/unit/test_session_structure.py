"""The LLM structures each Séance; the code checks it and only translates it (AD-9,
revised by Badr on 2026-12-31)."""

from dataclasses import replace

import pytest

from running.domain.hr_zones import to_five
from running.domain.intensity import IntensityRef, goal_pace
from running.domain.parameters import Parameters
from running.domain.session import (
    DraftBlock,
    DraftStep,
    InvalidSkeleton,
    PlannedRepeat,
    PlannedStep,
    SessionType,
    Settings,
    Volume,
    VolumeUnit,
    build,
    check_structure,
    drafts_of,
    main_ref,
    main_volume,
    planned_duration_s,
    re_resolved,
    rescale,
    resolve,
    standard,
    title,
    to_published,
    with_ref,
)
from running.domain.workout import StepKind

P = Parameters()
SETTINGS = Settings(
    threshold_s_per_km=265,
    parameters=P,
    hr_zones=to_five((130, 145, 158, 170, 185)),
    goal=goal_pace(3 * 3600 + 29 * 60, 42195, P),
)
R = IntensityRef
S, M = VolumeUnit.SECONDS, VolumeUnit.METRES


def step(kind: StepKind, ref: IntensityRef, amount: int, unit=S) -> DraftStep:
    return DraftStep(kind, ref, amount, unit)


# 20 min of warm-up, 6 × 800 m in I with 2 min of jog, 12 min of cool-down.
SIX_800 = (
    DraftBlock(1, (step(StepKind.WARMUP, R.Z2, 1200),)),
    DraftBlock(
        6,
        (step(StepKind.ACTIVE, R.I, 800, M), step(StepKind.RECOVERY, R.Z1, 120)),
    ),
    DraftBlock(1, (step(StepKind.COOLDOWN, R.Z1, 720),)),
)


def test_the_llm_structure_is_kept_and_only_its_references_resolved() -> None:
    blocks = resolve(SessionType.INTERVAL, SIX_800, SETTINGS)
    warmup, fractions, cooldown = blocks
    assert isinstance(warmup, PlannedStep) and warmup.duration_s == 1200
    assert warmup.hr is not None and (warmup.hr.first_zone, warmup.hr.last_zone) == (
        1,
        2,
    )
    assert isinstance(fractions, PlannedRepeat) and fractions.count == 6
    fast, jog = fractions.steps
    assert fast.distance_m == 800 and fast.pace is not None  # I: a pace
    assert jog.duration_s == 120 and jog.hr is not None  # the jog: heart rate
    assert isinstance(cooldown, PlannedStep) and cooldown.duration_s == 720
    assert title(SessionType.INTERVAL, Volume(4800, M), blocks) == (
        "Fractionné 6 × 800 m"
    )
    assert main_ref(SessionType.INTERVAL, blocks) is R.I
    assert main_volume(SessionType.INTERVAL, blocks, SETTINGS) == Volume(4800, M)


def test_a_threshold_session_may_hold_an_easy_part_between_its_blocs() -> None:
    two_by_ten = (
        DraftBlock(1, (step(StepKind.WARMUP, R.Z2, 900),)),
        DraftBlock(
            2,
            (step(StepKind.ACTIVE, R.T, 600), step(StepKind.ACTIVE, R.E, 180)),
        ),
        DraftBlock(1, (step(StepKind.COOLDOWN, R.Z1, 600),)),
    )
    check_structure(SessionType.THRESHOLD, two_by_ten)
    blocks = resolve(SessionType.THRESHOLD, two_by_ten, SETTINGS)
    # The work at T only: 2 × 10 min.
    assert main_volume(SessionType.THRESHOLD, blocks, SETTINGS) == Volume(1200, S)
    (_, repeat, _) = blocks
    assert isinstance(repeat, PlannedRepeat)
    assert repeat.steps[0].pace is not None and repeat.steps[1].hr is not None


def test_the_plain_structure_is_the_former_builder() -> None:
    """What the code builds alone (Épreuve, a type changed by hand, a footing) has
    not moved: 15 min of warm-up, fractions of 1000 m in I, 10 min of cool-down."""
    blocks = build(SessionType.INTERVAL, Volume(5000, M), R.I, SETTINGS)
    warmup, fractions, cooldown = blocks
    assert isinstance(warmup, PlannedStep) and warmup.duration_s == 900
    assert isinstance(fractions, PlannedRepeat) and fractions.count == 5
    assert fractions.steps[0].distance_m == 1000
    assert isinstance(cooldown, PlannedStep) and cooldown.duration_s == 600
    with pytest.raises(InvalidSkeleton):
        standard(SessionType.INTERVAL, Volume(5000, M), R.T)


def test_drafts_of_gives_back_what_the_llm_wrote() -> None:
    blocks = resolve(SessionType.INTERVAL, SIX_800, SETTINGS)
    assert drafts_of(blocks) == SIX_800


def test_a_new_threshold_moves_the_paces_never_the_structure() -> None:
    blocks = resolve(SessionType.INTERVAL, SIX_800, SETTINGS)
    faster = re_resolved(
        SessionType.INTERVAL, blocks, replace(SETTINGS, threshold_s_per_km=255)
    )
    assert drafts_of(faster) == SIX_800
    before, after = blocks[1], faster[1]
    assert isinstance(before, PlannedRepeat) and isinstance(after, PlannedRepeat)
    assert before.steps[0].pace is not None and after.steps[0].pace is not None
    assert after.steps[0].pace.low < before.steps[0].pace.low


def test_without_the_ai_a_shorter_volume_drops_repetitions_only() -> None:
    blocks = resolve(SessionType.INTERVAL, SIX_800, SETTINGS)
    shorter = rescale(SessionType.INTERVAL, blocks, Volume(3200, M), SETTINGS)
    assert shorter[0] == blocks[0] and shorter[2] == blocks[2]
    assert isinstance(shorter[1], PlannedRepeat) and shorter[1].count == 4
    assert main_volume(SessionType.INTERVAL, shorter, SETTINGS) == Volume(3200, M)


def test_without_the_ai_a_footing_in_minutes_is_scaled_in_km() -> None:
    footing = build(SessionType.EASY, Volume(2400, S), R.Z2, SETTINGS)
    longer = rescale(SessionType.EASY, footing, Volume(10000, M), SETTINGS)
    # Minutes kept as the unit, as long as 10 km at the zone 2 pace.
    assert planned_duration_s(longer, SETTINGS) > planned_duration_s(footing, SETTINGS)


@pytest.mark.parametrize(
    ("kind", "drafts"),
    [
        (SessionType.LONG, ()),
        (
            SessionType.EASY,  # a footing with fractions in I
            (DraftBlock(5, (step(StepKind.ACTIVE, R.I, 400, M),)),),
        ),
        (
            SessionType.TEMPO,  # a cool-down of 40 min
            (
                DraftBlock(1, (step(StepKind.ACTIVE, R.M, 1800),)),
                DraftBlock(1, (step(StepKind.COOLDOWN, R.Z1, 2400),)),
            ),
        ),
        (SessionType.RACE, (DraftBlock(1, (step(StepKind.ACTIVE, R.GOAL, 900),)),)),
    ],
)
def test_the_code_still_refuses_a_risky_or_meaningless_structure(
    kind: SessionType, drafts: tuple[DraftBlock, ...]
) -> None:
    with pytest.raises(InvalidSkeleton):
        check_structure(kind, drafts)


def test_without_the_ai_another_intensity_keeps_the_structure() -> None:
    blocks = resolve(SessionType.INTERVAL, SIX_800, SETTINGS)
    in_r = with_ref(SessionType.INTERVAL, blocks, R.R, SETTINGS)
    (fractions,) = [b for b in drafts_of(in_r) if b.count == 6]
    assert [s.ref for s in fractions.steps] == [R.R, R.Z1]
    with pytest.raises(InvalidSkeleton):
        with_ref(SessionType.INTERVAL, blocks, R.T, SETTINGS)


def test_a_repetition_cut_to_one_leaves_its_steps_and_stays_publishable() -> None:
    """One repetition is no repetition: the calendar refuses it (revue, bug 1)."""
    short = (
        DraftBlock(1, (step(StepKind.WARMUP, R.Z2, 1200),)),
        DraftBlock(
            2,
            (step(StepKind.ACTIVE, R.T, 2000, M), step(StepKind.RECOVERY, R.Z1, 120)),
        ),
    )
    blocks = resolve(SessionType.THRESHOLD, short, SETTINGS)
    cut = rescale(SessionType.THRESHOLD, blocks, Volume(2000, M), SETTINGS)
    assert all(isinstance(b, PlannedStep) for b in cut) and len(cut) == 3
    assert len(to_published(cut)) == 3
    # A Séance stored before the fix leaves too.
    repeat = next(b for b in blocks if isinstance(b, PlannedRepeat))
    assert len(to_published((replace(repeat, count=1),))) == 2


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(45, "45 s"), (90, "1 min 30"), (150, "2 min 30"), (180, "3 min"), (1000, "17")],
)
def test_a_fraction_is_named_to_the_second(seconds: int, text: str) -> None:
    drafts = (DraftBlock(5, (step(StepKind.ACTIVE, R.I, seconds),)),)
    blocks = resolve(SessionType.INTERVAL, drafts, SETTINGS)
    volume = main_volume(SessionType.INTERVAL, blocks, SETTINGS)
    name = title(SessionType.INTERVAL, volume, blocks)
    assert f"5 × {text}" in name
