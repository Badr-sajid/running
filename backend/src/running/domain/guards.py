"""Fixed safety rules every Plan goes through (FR-5, AD-12, AR36).

The LLM never judges a guard: these pure functions do, on the calendar that combines
the Courses already run with the Séances to come. A violation names the guard and the
gap, in the words the app shows.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from running.domain.parameters import Parameters
from running.domain.session import SessionType


class Guard(StrEnum):
    RUN_CAP = "run_cap"  # no run above run_cap_pct of the longest of the last 30 days
    WEEKLY_VOLUME = "weekly_volume"  # no week above 110 % of the last normal week
    AVAILABLE_DAYS = "available_days"
    LONG_RUN_DAY = "long_run_day"
    UNAVAILABILITY = "unavailability"
    MAX_SESSIONS = "max_sessions"
    ONE_PER_DAY = "one_per_day"
    RACE_DAY = "race_day"
    LIGHT_WEEK = "light_week"  # story 3.3
    INTENSITY_BAND = "intensity_band"  # story 3.3
    TAPER = "taper"  # story 5.2
    TEST = "test"  # a test at most every 4 weeks, none just before the Épreuve


SAFETY = frozenset({Guard.RUN_CAP, Guard.WEEKLY_VOLUME})


@dataclass(frozen=True)
class Violation:
    guard: Guard
    message: str
    day: date | None = None


@dataclass(frozen=True)
class DoneRun:
    """A Course already run, as gold has it (AD-26)."""

    day: date
    distance_m: int


@dataclass(frozen=True)
class PlannedSession:
    """A Séance of the candidate Plan, with what the code derives from its Blocs."""

    day: date
    kind: SessionType
    distance_m: int
    duration_s: int
    intensity_s: dict[str, int] | None = None  # seconds per reference, story 3.3


@dataclass(frozen=True)
class Preferences:
    """From the Profil (FR-2) and the Objectif (FR-4)."""

    available_days: frozenset[int]  # 0 = Monday
    long_run_day: int
    unavailable: tuple[tuple[date, date], ...]
    max_sessions_per_week: int


def monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def km(metres: float) -> str:
    return f"{metres / 1000:.1f}".replace(".", ",").removesuffix(",0") + " km"


NAMES = {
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

# How « Plan impossible » names the guard (UX-DR17).
GUARD_NAMES = {
    Guard.RUN_CAP: "Hausse d'une sortie",
    Guard.WEEKLY_VOLUME: "Hausse du volume de la semaine",
    Guard.AVAILABLE_DAYS: "Jours disponibles",
    Guard.LONG_RUN_DAY: "Jour de la sortie longue",
    Guard.UNAVAILABILITY: "Indisponibilité",
    Guard.MAX_SESSIONS: "Séances par semaine",
    Guard.ONE_PER_DAY: "Une Séance par jour",
    Guard.RACE_DAY: "Date cible",
    Guard.LIGHT_WEEK: "Semaine allégée",
    Guard.INTENSITY_BAND: "Répartition de l'intensité",
    Guard.TAPER: "Affûtage",
}


def _gain(value: int, reference: int, cap_pct: int) -> str:
    """« +20 % au lieu de 10 % max (22 km au plus) »: one decimal when the rounded
    gain would read as the cap itself, and the most allowed, for the next attempt."""
    gain = 100 * value / reference - 100
    shown = f"{gain:.0f}" if round(gain) > cap_pct - 100 else f"{gain:.1f}"
    most = reference * cap_pct // 100
    return (
        f"+{shown.replace('.', ',')} % au lieu de {cap_pct - 100} % max "
        f"({km(most)} au plus)"
    )


def run_cap(
    done: Sequence[DoneRun], planned: Sequence[PlannedSession], p: Parameters
) -> list[Violation]:
    """No Séance above `run_cap_pct` of the longest run of the 30 days before it,
    among Courses run and Séances to come. The Épreuve is exempt and never a
    reference for the Séances after it (FR-5, story 5.1)."""
    runs = [(r.day, r.distance_m) for r in done] + [
        (s.day, s.distance_m) for s in planned if s.kind is not SessionType.RACE
    ]
    out = []
    for session in planned:
        if session.kind is SessionType.RACE:
            continue
        start = session.day - timedelta(days=p.run_cap_window_days)
        window = [d for day, d in runs if start <= day < session.day]
        if not window:
            out.append(
                Violation(
                    Guard.RUN_CAP,
                    "Aucune course dans les 30 jours avant le "
                    f"{session.day:%d/%m} : pas de repère pour la distance.",
                    session.day,
                )
            )
            continue
        longest = max(window)
        # Integers on purpose: exactly the cap passes, one metre more does not.
        if session.distance_m * 100 > longest * p.run_cap_pct:
            out.append(
                Violation(
                    Guard.RUN_CAP,
                    f"{NAMES[session.kind]} à {km(session.distance_m)} : "
                    f"{_gain(session.distance_m, longest, p.run_cap_pct)}.",
                    session.day,
                )
            )
    return out


def weekly_volumes(
    done: Iterable[DoneRun], planned: Iterable[PlannedSession]
) -> dict[date, int]:
    """Metres per week, Monday to Sunday in the athlete's time zone: Courses run and
    Séances to come combined. Missed and cancelled Séances are not passed in; the
    Épreuve does not count (story 5.1)."""
    weeks: dict[date, int] = {}
    for day, metres in [(r.day, r.distance_m) for r in done] + [
        (s.day, s.distance_m) for s in planned if s.kind is not SessionType.RACE
    ]:
        weeks[monday(day)] = weeks.get(monday(day), 0) + metres
    return weeks


def light_weeks(weeks: dict[date, int], p: Parameters) -> set[date]:
    """Weeks at `light_week_pct` or less of the last normal week before them."""
    light: set[date] = set()
    last_normal: int | None = None
    for week in sorted(weeks):
        volume = weeks[week]
        if last_normal and volume * 100 <= last_normal * p.light_week_pct:
            light.add(week)
        else:
            last_normal = volume
    return light


def weekly_volume(
    done: Sequence[DoneRun], planned: Sequence[PlannedSession], p: Parameters
) -> list[Violation]:
    """No week with Séances to come above `weekly_cap_pct` of the last week that was
    not light: the week after a light week is compared to the one before it."""
    weeks = weekly_volumes(done, planned)
    light = light_weeks(weeks, p)
    planned_weeks = {monday(s.day) for s in planned}
    out = []
    last_normal: int | None = None
    week = min(weeks) if weeks else None
    while week is not None and week <= max(weeks):
        volume = weeks.get(week, 0)
        if (
            week in planned_weeks
            and last_normal
            and volume * 100 > last_normal * p.weekly_cap_pct
        ):
            out.append(
                Violation(
                    Guard.WEEKLY_VOLUME,
                    f"Semaine du {week:%d/%m} à {km(volume)} : "
                    f"{_gain(volume, last_normal, p.weekly_cap_pct)}.",
                    week,
                )
            )
        if week not in light and volume > 0:
            last_normal = volume
        week += timedelta(days=7)
    return out


def preferences(
    planned: Sequence[PlannedSession], prefs: Preferences, race_day: date | None
) -> list[Violation]:
    out = []
    per_day: dict[date, int] = {}
    per_week: dict[date, int] = {}
    for s in planned:
        per_day[s.day] = per_day.get(s.day, 0) + 1
        if s.kind is SessionType.RACE:
            continue
        per_week[monday(s.day)] = per_week.get(monday(s.day), 0) + 1
        label = f"{NAMES[s.kind]} du {s.day:%d/%m}"
        if s.day == race_day:
            out.append(
                Violation(Guard.RACE_DAY, f"{label} : jour de l'Épreuve.", s.day)
            )
        if s.day.weekday() not in prefs.available_days:
            out.append(
                Violation(
                    Guard.AVAILABLE_DAYS, f"{label} : jour non disponible.", s.day
                )
            )
        if s.kind is SessionType.LONG and s.day.weekday() != prefs.long_run_day:
            out.append(
                Violation(
                    Guard.LONG_RUN_DAY,
                    f"{label} : hors de ton jour de sortie longue.",
                    s.day,
                )
            )
        if any(start <= s.day <= end for start, end in prefs.unavailable):
            out.append(
                Violation(
                    Guard.UNAVAILABILITY,
                    f"{label} : pendant une période d'indisponibilité.",
                    s.day,
                )
            )
    out += [
        Violation(Guard.ONE_PER_DAY, f"Deux séances le {day:%d/%m}.", day)
        for day, n in per_day.items()
        if n > 1
    ]
    out += [
        Violation(
            Guard.MAX_SESSIONS,
            f"Semaine du {week:%d/%m} : {n} séances au lieu de "
            f"{prefs.max_sessions_per_week} max.",
            week,
        )
        for week, n in per_week.items()
        if n > prefs.max_sessions_per_week
    ]
    return out


def sessions_per_week(
    done: Sequence[DoneRun],
    planned: Sequence[PlannedSession],
    prefs: Preferences,
    p: Parameters,
    first_day: date,
    last_day: date,
    race_day: date | None = None,
    taper_start: date | None = None,
) -> list[Violation]:
    """The number of Séances chosen in the Objectif is a target, not only a maximum:
    each week of a new Plan holds it. One fewer is allowed in a week that is short
    (the first and the last), light, in the taper or with the Épreuve; a week with
    fewer possible days than the target holds as many as it can. Generation only: a
    Séance cancelled later is never refused for it."""
    weeks: dict[date, int] = {}
    for s in planned:
        if s.kind is not SessionType.RACE:
            weeks[monday(s.day)] = weeks.get(monday(s.day), 0) + 1
    light = light_weeks(weekly_volumes(done, planned), p)
    target = prefs.max_sessions_per_week
    out = []
    week = monday(first_day)
    while week <= last_day:
        days = [week + timedelta(days=i) for i in range(7)]
        inside = [d for d in days if first_day <= d <= last_day]
        possible = [
            d
            for d in inside
            if d.weekday() in prefs.available_days
            and d != race_day
            and not any(start <= d <= end for start, end in prefs.unavailable)
        ]
        eased = (
            len(inside) < 7
            or week in light
            or (taper_start is not None and week >= taper_start)
            or (race_day is not None and race_day in days)
        )
        wanted = min(target - (1 if eased else 0), len(possible))
        n = weeks.get(week, 0)
        if n < wanted:
            out.append(
                Violation(
                    Guard.MAX_SESSIONS,
                    f"Semaine du {week:%d/%m} : {n} séance{'s' if n > 1 else ''} au "
                    f"lieu de {target} demandées"
                    + (f" ({wanted} au moins cette semaine)" if wanted < target else "")
                    + ".",
                    week,
                )
            )
        week += timedelta(days=7)
    return out


def check(
    done: Sequence[DoneRun],
    planned: Sequence[PlannedSession],
    prefs: Preferences,
    p: Parameters,
    race_day: date | None = None,
) -> list[Violation]:
    """Every guard of story 3.2, safety first; the two that compare with the history
    only while `history_guards` is on."""
    safety = (
        run_cap(done, planned, p) + weekly_volume(done, planned, p)
        if p.history_guards
        else []
    )
    return (
        safety
        + preferences(planned, prefs, race_day)
        + spaced_tests(planned, p, race_day)
    )


def spaced_tests(
    planned: Sequence[PlannedSession], p: Parameters, race_day: date | None = None
) -> list[Violation]:
    """A séance test is a measure, not training (Badr, 2027-01-01): spaced out, and
    never in the last weeks before the Épreuve."""
    out = []
    last: date | None = None
    for s in sorted(planned, key=lambda s: s.day):
        if s.kind is not SessionType.TEST:
            continue
        label = f"Test du {s.day:%d/%m}"
        if last is not None and (s.day - last).days < p.test_min_gap_days:
            out.append(
                Violation(
                    Guard.TEST,
                    f"{label} : un test au plus tous les {p.test_min_gap_days} jours.",
                    s.day,
                )
            )
        if race_day is not None and 0 <= (race_day - s.day).days < p.test_race_gap_days:
            out.append(
                Violation(
                    Guard.TEST,
                    f"{label} : aucun test dans les {p.test_race_gap_days} jours "
                    "avant l'Épreuve.",
                    s.day,
                )
            )
        last = s.day
    return out
