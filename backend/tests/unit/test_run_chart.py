"""Story 4.17: the graph by type, from a synthetic run (UX-DR37, NFR8)."""

from running.domain.compliance import RunLap, evaluate
from running.domain.intensity import HrBand, IntensityRef, PaceBand
from running.domain.parameters import Parameters
from running.domain.run_chart import MISSING, ChartKind, RunSeries, chart, points
from running.domain.session import PlannedRepeat, PlannedStep, SessionType
from running.domain.workout import StepKind

P = Parameters()
FAST = PlannedStep(
    StepKind.ACTIVE, IntensityRef.I, pace=PaceBand(240, 250), distance_m=1000
)
REST = PlannedStep(
    StepKind.RECOVERY, IntensityRef.Z1, hr=HrBand(0, 130, 1, 1), duration_s=120
)
EASY = PlannedStep(
    StepKind.ACTIVE, IntensityRef.Z2, hr=HrBand(130, 145, 2, 2), duration_s=1800
)


def steady(seconds: int, m_per_s: float, hr: int, gap: bool = True) -> RunSeries:
    t = tuple(range(seconds + 1))
    return RunSeries(
        t,
        tuple(i * m_per_s for i in t),
        (hr,) * len(t),
        (m_per_s,) * len(t) if gap else (0.0,) * len(t),
    )


def test_one_point_a_minute_with_its_pace_and_hr() -> None:
    pts = points(steady(600, 1000 / 300, 142))
    assert len(pts) == 10
    assert {(p.pace_s_per_km, p.hr) for p in pts} == {(300, 142)}


def test_without_gap_the_pace_comes_from_distance_and_time() -> None:
    pts = points(steady(300, 1000 / 330, 150, gap=False))
    assert {p.pace_s_per_km for p in pts} == {330}


def test_standing_still_leaves_a_hole_not_a_spike() -> None:
    s = steady(180, 0.0, 120, gap=False)
    assert {p.pace_s_per_km for p in points(s)} == {None}


def test_a_fractionne_shows_each_repetition_and_marks_the_ones_off_target() -> None:
    blocks = [PlannedRepeat(2, (FAST, REST))]
    laps = [
        RunLap(244, 1000.0, 170, 244),
        RunLap(120, 300.0, 140, None),
        RunLap(270, 1000.0, 172, 270),
        RunLap(120, 300.0, 140, None),
    ]
    c = chart(SessionType.INTERVAL, blocks, evaluate(blocks, laps, P), None)
    assert c.kind is ChartKind.REPS
    assert [(r.number, r.pace_s_per_km, r.off_target) for r in c.reps] == [
        (1, 244, False),
        (2, 270, True),
    ]
    assert (c.reps[0].low, c.reps[0].high) == (240, 250)


def test_a_long_run_stacks_hr_then_pace() -> None:
    c = chart(SessionType.LONG, [EASY], None, steady(3600, 3.0, 140))
    assert c.kind is ChartKind.HR_PACE and len(c.points) == 60


def test_a_footing_shows_its_hr_against_the_zone() -> None:
    c = chart(SessionType.EASY, [EASY], None, steady(1800, 3.0, 140))
    assert (c.kind, c.hr_low, c.hr_high) == (ChartKind.HR, 130, 145)


def test_a_course_libre_shows_its_pace() -> None:
    assert chart(None, [], None, steady(600, 3.0, 140)).kind is ChartKind.PACE


def test_missing_data_gives_a_message_instead_of_a_curve() -> None:
    for kind in (None, SessionType.LONG, SessionType.EASY, SessionType.INTERVAL):
        c = chart(kind, [], None, None)
        assert (c.kind, c.message, c.points) == (ChartKind.NONE, MISSING, ())
