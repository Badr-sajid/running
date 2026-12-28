"""Story 4.4: each Bloc against its lap (FR13), every figure recomputed (NFR8)."""

from running.domain.compliance import (
    Basis,
    Code,
    RunLap,
    Status,
    Verdict,
    drift_on_last_third,
    evaluate,
)
from running.domain.intensity import HrBand, IntensityRef, PaceBand
from running.domain.parameters import Parameters
from running.domain.session import PlannedRepeat, PlannedStep
from running.domain.workout import StepKind

P = Parameters()


def pace_step(metres: int = 1000, low: int = 240, high: int = 250) -> PlannedStep:
    return PlannedStep(
        StepKind.ACTIVE, IntensityRef.I, pace=PaceBand(low, high), distance_m=metres
    )


def hr_step(seconds: int, low: int = 130, high: int = 145) -> PlannedStep:
    return PlannedStep(
        StepKind.ACTIVE,
        IntensityRef.Z2,
        hr=HrBand(low, high, 2, 2),
        duration_s=seconds,
    )


def lap_at(gap: int | None, metres: int = 1000, raw: int = 250) -> RunLap:
    return RunLap(raw * metres // 1000, float(metres), 160, gap)


def hr_lap(seconds: int, hr_in: int, hr_out: int = 0) -> RunLap:
    """1 s samples: `hr_in` seconds at 140 bpm, then `hr_out` seconds at 170."""
    hr = (140,) * hr_in + (170,) * hr_out
    return RunLap(
        seconds, seconds * 3.0, 150, None, hr + (hr[-1],), tuple(range(seconds + 1))
    )


def test_a_pace_bloc_holds_to_4_15_and_fails_at_4_16() -> None:
    assert (
        evaluate([pace_step()], [lap_at(255)], P).steps[0].verdict is Verdict.RESPECTED
    )
    assert (
        evaluate([pace_step()], [lap_at(256)], P).steps[0].verdict is Verdict.OFF_TARGET
    )


def test_too_fast_is_off_target_too() -> None:
    (step,) = evaluate([pace_step()], [lap_at(234)], P).steps
    assert (step.verdict, step.measured) == (Verdict.OFF_TARGET, 234)


def test_without_gap_the_raw_pace_is_used_and_said() -> None:
    result = evaluate([pace_step()], [lap_at(None, raw=245)], P)
    assert result.raw_pace
    assert (result.steps[0].basis, result.steps[0].measured) == (Basis.RAW, 245)


def test_an_hr_bloc_holds_with_80_percent_of_its_time_in_range() -> None:
    held = evaluate([hr_step(600)], [hr_lap(600, 480, 120)], P).steps[0]
    assert (held.verdict, held.measured) == (Verdict.RESPECTED, 80)
    lost = evaluate([hr_step(600)], [hr_lap(600, 470, 130)], P).steps[0]
    assert lost.verdict is Verdict.OFF_TARGET


def test_past_an_hour_only_the_first_two_thirds_count() -> None:
    # 90 min: in range for the first hour, above it for the last 30 min.
    (step,) = evaluate([hr_step(5400)], [hr_lap(5400, 3600, 1800)], P).steps
    assert (step.verdict, step.measured) == (Verdict.RESPECTED, 100)


def test_an_hr_bloc_under_five_minutes_is_not_judged_and_leaves_the_score() -> None:
    blocks = [pace_step(), hr_step(120)]
    result = evaluate(blocks, [lap_at(245), hr_lap(120, 0, 120)], P)
    assert [s.verdict for s in result.steps] == [Verdict.RESPECTED, Verdict.NOT_JUDGED]
    assert (result.score_pct, result.respected) == (100, True)


def test_four_blocs_out_of_five_make_80_percent_and_a_respected_seance() -> None:
    blocks = [PlannedRepeat(5, (pace_step(),))]
    laps = [lap_at(245)] * 4 + [lap_at(270)]
    result = evaluate(blocks, laps, P)
    assert (result.status, result.score_pct, result.respected) == (
        Status.EVALUATED,
        80,
        True,
    )


def test_laps_that_do_not_follow_the_blocs_give_a_global_analysis() -> None:
    result = evaluate([pace_step(), pace_step()], [lap_at(245)], P)
    assert (result.status, result.code, result.steps) == (
        Status.NOT_EVALUABLE,
        Code.LAP_MISMATCH,
        (),
    )
    shifted = evaluate([pace_step(1000)], [lap_at(245, metres=1300)], P)
    assert shifted.code is Code.LAP_MISMATCH


def test_no_bloc_to_judge_is_not_evaluable() -> None:
    result = evaluate([hr_step(120)], [hr_lap(120, 120)], P)
    assert (result.status, result.code) == (Status.NOT_EVALUABLE, Code.NO_JUDGED_STEP)


def test_a_rise_on_the_last_third_is_a_normal_drift() -> None:
    assert drift_on_last_third(hr_lap(5400, 3600, 1800), high=145)
    assert not drift_on_last_third(hr_lap(5400, 5400), high=145)
