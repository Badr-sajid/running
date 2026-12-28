"""Stories 4.5 and 4.6: « Tes données » by type, and the État du jour (NFR8)."""

from running.domain.compliance import RunLap, evaluate
from running.domain.feeling import Feeling
from running.domain.figures import FigureKind, RunFacts, figures
from running.domain.intensity import HrBand, IntensityRef, PaceBand
from running.domain.matrix import state_of_day
from running.domain.parameters import Parameters
from running.domain.session import PlannedRepeat, PlannedStep, SessionType
from running.domain.workout import StepKind

P = Parameters()
RUN = RunFacts(distance_m=10000, moving_time_s=3000, average_hr=150, gap_s_per_km=295)


def fast(metres: int = 1000) -> PlannedStep:
    return PlannedStep(
        StepKind.ACTIVE, IntensityRef.I, pace=PaceBand(240, 250), distance_m=metres
    )


def easy(seconds: int) -> PlannedStep:
    return PlannedStep(
        StepKind.ACTIVE, IntensityRef.Z2, hr=HrBand(130, 145, 2, 2), duration_s=seconds
    )


def recovery() -> PlannedStep:
    return PlannedStep(
        StepKind.RECOVERY, IntensityRef.Z1, hr=HrBand(0, 130, 1, 1), duration_s=120
    )


def lap(metres: float, seconds: int, hr: int, gap: int | None) -> RunLap:
    return RunLap(seconds, metres, hr, gap)


def hr_lap(seconds: int, in_range: int) -> RunLap:
    hr = (140,) * in_range + (160,) * (seconds - in_range + 1)
    return RunLap(seconds, seconds * 3.0, 141, None, hr, tuple(range(seconds + 1)))


def kinds(result) -> list[tuple[FigureKind, int]]:
    return [(f.kind, f.value) for f in result]


def test_intervals_show_the_fast_blocs_pace_against_target() -> None:
    blocks = [PlannedRepeat(2, (fast(), recovery()))]
    laps = [
        lap(1000, 244, 170, 244),
        lap(300, 120, 140, None),
        lap(1000, 248, 174, 246),
        lap(300, 120, 140, None),
    ]
    compliance = evaluate(blocks, laps, P)
    result = figures(SessionType.INTERVAL, blocks, laps, RUN, compliance)
    assert kinds(result) == [
        (FigureKind.PACE_VS_TARGET, 245),  # (244 + 246) / 2, GAP
        (FigureKind.DISTANCE, 10000),
        (FigureKind.AVERAGE_HR, 172),
    ]
    assert (result[0].low, result[0].high) == (240, 250)


def test_an_easy_run_shows_its_time_in_zone() -> None:
    blocks = [easy(1800)]
    laps = [hr_lap(1800, 1530)]
    compliance = evaluate(blocks, laps, P)
    result = figures(SessionType.EASY, blocks, laps, RUN, compliance)
    # The comparable-pace HR trend is not delivered yet: the average pace instead.
    assert kinds(result) == [
        (FigureKind.TIME_IN_ZONE, 85),
        (FigureKind.DISTANCE, 10000),
        (FigureKind.AVERAGE_PACE, 295),
    ]


def test_a_long_run_shows_its_distance_first() -> None:
    blocks = [easy(5400)]
    laps = [hr_lap(5400, 3600)]
    compliance = evaluate(blocks, laps, P)
    result = figures(SessionType.LONG, blocks, laps, RUN, compliance)
    assert kinds(result) == [
        (FigureKind.DISTANCE, 10000),
        (FigureKind.TIME_IN_ZONE, 100),  # the first two thirds only
        (FigureKind.AVERAGE_PACE, 295),
    ]


def test_a_course_libre_shows_distance_pace_and_hr() -> None:
    result = figures(None, [], [], RUN, None)
    assert kinds(result) == [
        (FigureKind.DISTANCE, 10000),
        (FigureKind.AVERAGE_PACE, 295),
        (FigureKind.AVERAGE_HR, 150),
    ]


def test_without_gap_the_average_pace_is_the_raw_one() -> None:
    raw = RunFacts(10000, 3000, None, None)
    assert kinds(figures(None, [], [], raw, None)) == [
        (FigureKind.DISTANCE, 10000),
        (FigureKind.AVERAGE_PACE, 300),
    ]


def test_laps_off_the_blocs_fall_back_to_the_average_pace() -> None:
    blocks = [fast(), fast()]
    laps = [lap(1500, 370, 170, 247)]
    compliance = evaluate(blocks, laps, P)
    result = figures(SessionType.INTERVAL, blocks, laps, RUN, compliance)
    assert kinds(result)[0] == (FigureKind.AVERAGE_PACE, 295)


def test_the_six_cells_of_the_matrix() -> None:
    blocks = [fast()]
    held = evaluate(blocks, [lap(1000, 245, 170, 245)], P)
    missed = evaluate(blocks, [lap(1000, 280, 170, 280)], P)
    assert state_of_day(Feeling.HARD, held).label == "à la limite, à surveiller"
    assert state_of_day(Feeling.EASY, held).label == "marge, en progrès"
    assert state_of_day(Feeling.NORMAL, held).label == "dans le Plan"
    assert state_of_day(Feeling.HARD, missed).label == "fatigue probable"
    assert state_of_day(Feeling.NORMAL, missed).label == "exécution à revoir"
    assert (
        state_of_day(Feeling.EASY, missed).label
        == "Séance mal calibrée ou trop prudente"
    )


def test_without_a_conformite_the_feeling_stands_alone() -> None:
    state = state_of_day(Feeling.HARD, None)
    assert (state.respected, state.label) == (None, "dur · non comparé au plan")
