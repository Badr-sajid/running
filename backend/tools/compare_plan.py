"""Comparison of story 5.7 (SM-5): the app's Plan beside the old method's plan.

The grid is written first, before either plan is read: the tool refuses to run
without it and copies it, with its date, at the top of the report. The app's Plan
is made as on the old plan's start day: that day is « today », the Courses after it
are ignored, and the same generation code runs (guards, method, LLM cycle). Nothing
is written to the app nor to intervals.icu: runs are read only. The report goes
outside the repository, for Badr to grade both plans side by side.

    set -a; . ./.env; set +a
    uv run python tools/compare_plan.py --spec /opt/running/compare/spec.json \\
        --grid /opt/running/compare/grille.md --old /opt/running/compare/ancien.md \\
        --out /opt/running/compare/rapport.md

spec.json (never in the repository):

    {"start": "2027-01-04",
     "goal": {"distance_m": 42195, "time_s": 12600, "target_day": "2027-04-11",
              "race": true, "max_sessions_per_week": 5, "secondary": []},
     "available_days": [1, 2, 3, 5, 6], "long_run_day": 6,
     "unavailable": [["2027-02-15", "2027-02-21"]],
     "threshold_s_per_km": 255, "hr_zones": [130, 145, 158, 170, 185],
     "injuries_current": "", "injuries_past": ""}

Days are 0 = lundi … 6 = dimanche, as in the app.
"""

import argparse
import hashlib
import json
import sys
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from running.application.plan_generation import CallLog, Failed, Generated, generate
from running.application.plans import HISTORY_DAYS
from running.domain.guards import DoneRun, Preferences
from running.domain.hr_zones import to_five
from running.domain.intensity import goal_pace
from running.domain.method import choose
from running.domain.parameters import Parameters
from running.domain.plan_generation import BuiltSession, GenerationInput, Goal
from running.domain.session import Settings

# The repository, or /app in the image, which has no .git (and whose parents[2] is /).
_HERE = Path(__file__).resolve()
REPO = next((d for d in _HERE.parents if (d / ".git").exists()), _HERE.parents[1])

RUN_TYPES = frozenset({"Run", "TrailRun", "VirtualRun"})
DAY_NAMES = ("lun", "mar", "mer", "jeu", "ven", "sam", "dim")


def done_runs(activities: list[dict[str, Any]], start: date) -> tuple[DoneRun, ...]:
    """The Courses up to the start day: the ones after it did not exist yet."""
    out = []
    for a in activities:
        if a.get("type") not in RUN_TYPES:
            continue
        day = datetime.fromisoformat(a["start_date_local"]).date()
        if day <= start:
            out.append(DoneRun(day, int(a.get("distance") or 0)))
    return tuple(sorted(out, key=lambda r: r.day))


def generation_input(
    spec: dict[str, Any], done: tuple[DoneRun, ...]
) -> GenerationInput:
    p = Parameters()
    start = date.fromisoformat(spec["start"])
    g = spec["goal"]
    goal = Goal(
        distance_m=g["distance_m"],
        time_s=g["time_s"],
        target_day=date.fromisoformat(g["target_day"]),
        max_sessions_per_week=g["max_sessions_per_week"],
        secondary=tuple(g.get("secondary", ())),
        race=g.get("race", True),
    )
    return GenerationInput(
        today=start,
        goal=goal,
        preferences=Preferences(
            available_days=frozenset(spec["available_days"]),
            long_run_day=spec["long_run_day"],
            unavailable=tuple(
                (date.fromisoformat(a), date.fromisoformat(b))
                for a, b in spec.get("unavailable", ())
            ),
            max_sessions_per_week=goal.max_sessions_per_week,
        ),
        done=done,
        settings=Settings(
            threshold_s_per_km=spec["threshold_s_per_km"],
            parameters=p,
            hr_zones=to_five(tuple(spec["hr_zones"]), p.hr_zone_count),
            goal=goal_pace(goal.time_s, goal.distance_m, p),
        ),
        method=choose(list(done), start, p),
        injuries_current=spec.get("injuries_current", ""),
        injuries_past=spec.get("injuries_past", ""),
    )


def _volume(s: BuiltSession) -> str:
    km = f"{s.distance_m / 1000:.1f} km".replace(".", ",")
    return f"{km} · {s.duration_s // 60} min"


def plan_table(sessions: tuple[BuiltSession, ...], first_day: date) -> str:
    lines = [
        "| Sem. | Jour | Séance | Volume | But |",
        "| --- | --- | --- | --- | --- |",
    ]
    for s in sessions:
        week = (s.day - first_day).days // 7 + 1
        lines.append(
            f"| {week} | {DAY_NAMES[s.day.weekday()]} {s.day:%d/%m} | {s.kind.value} "
            f"| {_volume(s)} | {s.purpose} |"
        )
    weeks: dict[int, int] = {}
    for s in sessions:
        week = (s.day - first_day).days // 7 + 1
        weeks[week] = weeks.get(week, 0) + s.distance_m
    totals = ", ".join(f"S{w} {m / 1000:.0f} km" for w, m in sorted(weeks.items()))
    return "\n".join(lines) + f"\n\nVolume par semaine : {totals}."


def report(
    grid: Path,
    old: str,
    outcome: Generated | Failed,
    inp: GenerationInput,
    costs: list[CallLog],
    now: datetime,
) -> str:
    grid_text = grid.read_text()
    fixed = datetime.fromtimestamp(grid.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    digest = hashlib.sha256(grid_text.encode()).hexdigest()[:12]
    cost = sum(c.cost_eur for c in costs)
    if isinstance(outcome, Generated):
        app = (
            f"**Raison du plan** : {outcome.candidate.rationale}\n\n"
            + plan_table(outcome.candidate.sessions, inp.first_day)
            + f"\n\n{outcome.attempts} tentative(s), {len(costs)} appel(s),"
            f" {cost:.2f} €."
        )
    else:
        app = f"**Aucun Plan** : {outcome.code} — {outcome.message}"
    score = (
        "| Critère de la grille | Plan de l'app | Ancien plan | Défaut à corriger |\n"
        "| --- | --- | --- | --- |\n| | | | |"
    )
    return "\n\n".join(
        [
            f"# Comparaison avec l'ancienne méthode (story 5.7) — {now:%Y-%m-%d}",
            f"Départ : {inp.today.isoformat()} · objectif : "
            f"{inp.goal.distance_m / 1000:g} km en {inp.goal.time_s // 60} min le "
            f"{inp.goal.target_day.isoformat()}"
            + (" (épreuve)" if inp.goal.race else "")
            + f" · {len(inp.done)} Courses connues ce jour-là.",
            f"## Grille (fixée le {fixed}, empreinte {digest})",
            grid_text.strip(),
            "## Plan de l'application",
            app,
            "## Ancien plan",
            old.strip(),
            "## Notes",
            score,
            "Chaque défaut du Plan de l'application devient une correction de la "
            "génération, puis la comparaison est refaite.",
        ]
    )


def run(
    spec: dict[str, Any],
    activities: Callable[[date, date], list[dict[str, Any]]],
    llm,
) -> tuple[Generated | Failed, GenerationInput, list[CallLog]]:
    start = date.fromisoformat(spec["start"])
    done = done_runs(activities(start - timedelta(days=HISTORY_DAYS), start), start)
    inp = generation_input(spec, done)
    costs: list[CallLog] = []
    return generate(inp, llm, costs.append), inp, costs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("spec", "grid", "old", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    paths = [args.spec, args.grid, args.old, args.out]
    if any(p.resolve().is_relative_to(REPO) for p in paths):
        print(
            "Spec, grille, plans et rapport restent hors du dépôt (AR30).",
            file=sys.stderr,
        )
        return 2
    if not args.grid.is_file() or not args.grid.read_text().strip():
        print("Écris d'abord la grille, avant de lire les deux plans.", file=sys.stderr)
        return 2

    import uuid

    from running.adapters.clock.system import SystemClock
    from running.adapters.credentials.env import EnvCredentials
    from running.adapters.intervals.client import IntervalsClient
    from running.adapters.intervals.source import IntervalsSource
    from running.adapters.llm.anthropic_llm import AnthropicLlm

    key = EnvCredentials().intervals_api_key(uuid.uuid4())  # one athlete (AD-16)
    source = IntervalsSource(IntervalsClient(key))
    spec = json.loads(args.spec.read_text())
    outcome, inp, costs = run(spec, source.activities, AnthropicLlm())
    text = report(
        args.grid, args.old.read_text(), outcome, inp, costs, SystemClock().now()
    )
    args.out.write_text(text + "\n")
    print(f"{type(outcome).__name__} · rapport : {args.out.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
