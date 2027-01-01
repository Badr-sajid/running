"""Mode Reprise (story 7.6, AD-28, FR24): after 14 days or more without a run.

One function sees the break (`recent_break`), one computes the end of the mode
(`recovery_end_on`); the marks are frozen on the Plan and the guards read them,
never recomputing them (AD-12). The detraining factor touches the paces only."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from running.domain.guards import DoneRun, Guard, PlannedSession, Violation, km
from running.domain.parameters import Parameters
from running.domain.session import SessionType

GOAL_REF = "GOAL"


@dataclass(frozen=True)
class Break:
    last_run_before: date  # the last Course before the break
    first_run_after: date | None  # None: the break goes on

    def days(self, today: date) -> int:
        return ((self.first_run_after or today) - self.last_run_before).days


@dataclass(frozen=True)
class Marks:
    """Frozen on the Plan at its generation (AD-28)."""

    started_on: date  # the first Course after the break, or the first Séance
    last_run_before: date
    last_normal_week_start: date
    last_normal_week_volume_m: int
    last_normal_week_longest_m: int


def recent_break(run_days: Iterable[date], today: date, p: Parameters) -> Break | None:
    """A break of `stop_days` or more, in progress or ended less than `stop_days`
    ago. None without any run: nothing to come back from."""
    days = sorted({d for d in run_days if d <= today})
    gap = timedelta(days=p.stop_days)
    if not days:
        return None
    if today - days[-1] >= gap:
        return Break(days[-1], None)
    for earlier, later in zip(reversed(days[:-1]), reversed(days[1:]), strict=True):
        if later - earlier >= gap:
            return Break(earlier, later) if today - later < gap else None
    return None


def comeback_of(
    accepted_on: date, run_days: Iterable[date], p: Parameters
) -> date | None:
    """The first Course after the break of a Mode Reprise accepted on that day: run
    at most `stop_days` before the acceptance, or after it (AD-28)."""
    days = sorted(set(run_days))
    gap = timedelta(days=p.stop_days)
    return min(
        (
            b
            for a, b in zip(days, days[1:], strict=False)
            if b - a >= gap and b > accepted_on - gap
        ),
        default=None,
    )


def recovery_end_on(marks: Marks, p: Parameters) -> date:
    """The first day D with D − 30 days after the last run before the break and
    D at least `recovery_min_days` after the comeback (AD-28)."""
    return max(
        marks.last_run_before + timedelta(days=p.run_cap_window_days + 1),
        marks.started_on + timedelta(days=p.recovery_min_days),
    )


def factor_pct(days: int, p: Parameters) -> int:
    """The detraining factor, as a % of the speed, by length of the break."""
    pct = 100
    for threshold, value in p.recovery_factor_pct:
        if days >= threshold:
            pct = value
    return pct


def slowed(s_per_km: int, pct: int) -> int:
    """Speed × factor: the pace gets slower by the inverse."""
    return round(s_per_km * 100 / pct)


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def marks_for(
    brk: Break, done: Sequence[DoneRun], first_day: date, p: Parameters
) -> Marks:
    """The last normal week before the break: the last ISO week over by the last run,
    skipping a light one (at most `light_week_pct` of the week before). The week the
    break cut short only serves when there is no other."""
    weeks: dict[date, list[int]] = {}
    for r in done:
        if r.day <= brk.last_run_before:
            weeks.setdefault(_monday(r.day), []).append(r.distance_m)
    chosen = _monday(brk.last_run_before)
    complete = [w for w in weeks if w + timedelta(days=6) <= brk.last_run_before]
    for monday in sorted(complete or weeks, reverse=True):
        before = weeks.get(monday - timedelta(days=7))
        if before and sum(weeks[monday]) * 100 <= sum(before) * p.light_week_pct:
            continue
        chosen = monday
        break
    runs = weeks.get(chosen, [0])
    return Marks(
        started_on=brk.first_run_after or first_day,
        last_run_before=brk.last_run_before,
        last_normal_week_start=chosen,
        last_normal_week_volume_m=sum(runs),
        last_normal_week_longest_m=max(runs),
    )


def first_week(marks: Marks) -> date:
    """The first complete ISO week starting on or after the comeback."""
    start = marks.started_on
    return start if start.weekday() == 0 else _monday(start) + timedelta(days=7)


def first_periods(marks: Marks, p: Parameters) -> tuple[tuple[date, date, int], ...]:
    """(start, end, metres at most): the days before the first complete week, capped
    in proportion, then that week (AD-28)."""
    week = first_week(marks)
    cap = marks.last_normal_week_volume_m * p.recovery_volume_pct // 100
    days_before = (week - marks.started_on).days
    return (
        (marks.started_on, week, cap * days_before // 7),
        (week, week + timedelta(days=7), cap),
    )


def check(
    marks: Marks,
    planned: Sequence[PlannedSession],
    p: Parameters,
    done: Sequence[DoneRun] = (),
) -> list[Violation]:
    """Half the last normal week, the Courses run since the comeback included, the
    first Séance no longer than its longest run, and no race pace before the end of
    the mode, the Épreuve aside (AD-8)."""
    out: list[Violation] = []
    others = sorted(
        (s for s in planned if s.kind is not SessionType.RACE), key=lambda s: s.day
    )
    if others and others[0].distance_m > marks.last_normal_week_longest_m:
        out.append(
            Violation(
                Guard.RUN_CAP,
                f"Reprise : première Séance à {km(others[0].distance_m)}, au-delà de "
                f"ta plus longue sortie de ta dernière semaine normale "
                f"({km(marks.last_normal_week_longest_m)}).",
                others[0].day,
            )
        )
    for start, end, limit in first_periods(marks, p):
        coming = sum(s.distance_m for s in others if start <= s.day < end)
        run = sum(r.distance_m for r in done if start <= r.day < end)
        if coming and coming + run > limit:
            already = f", dont {km(run)} déjà courus" if run else ""
            out.append(
                Violation(
                    Guard.WEEKLY_VOLUME,
                    f"Reprise : {km(coming + run)} la première semaine{already}, "
                    f"au-delà de {p.recovery_volume_pct} % de ta dernière semaine "
                    f"normale ({km(limit)}).",
                    start,
                )
            )
    end_on = recovery_end_on(marks, p)
    for s in others:
        if s.day < end_on and (s.intensity_s or {}).get(GOAL_REF, 0) > 0:
            out.append(
                Violation(
                    Guard.INTENSITY_BAND,
                    f"Reprise : pas d'allure de course avant le {end_on:%d/%m}.",
                    s.day,
                )
            )
    return out


def unreferenced(v: Violation) -> bool:
    """A run cap without any run in its 30 days: in Mode Reprise, the rule of the
    first Séance bounds it instead (AD-28)."""
    return v.guard is Guard.RUN_CAP and v.message.startswith("Aucune course")
