"""The launch gate (story 4.15, AR43, NFR9, AR68): is everything ready for a real Plan?

On the VPS, in the worker container, once the measures are done (see
docs/procedures/story-4-15-porte-de-lancement.md):

    dc exec worker /app/.venv/bin/python tools/launch_check.py \\
        --restored-on 2027-01-12 --ci-green v0.9.0 \\
        --duckdb "report:2027-04-30:dbt-duckdb pas encore compatible"

It reads only: the timings of the jobs the app waited for, the backups, the
parameters. It prints each check, then « Lancement autorisé » or what blocks, and
exits 1 while anything blocks.
"""

import argparse
import statistics
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import duckdb
from sqlalchemy import Engine, text

from running.domain.backup import BackupState, BackupView
from running.domain.parameters import Parameters

WINDOW_DAYS = 30
MIN_SAMPLES = 3
DUCKDB_DEADLINE = date(2027, 2, 28)  # AR68: DuckDB 1.5 unmaintained after March 2027
# What the user waits for (NFR9): the job from its request to its end.
TIMED = {
    "running:feedback": ("Feedback", 30),
    "running:generate_plan": ("Plan", 120),
    "running:sync": ("Question du Ressenti (synchro)", 30),
}
# A job that ends without its Plan or its avis still « succeeds » for the queue: only
# an accepted LLM answer makes it a measure.
DURATIONS = text(
    """
    select j.task_name,
           extract(epoch from max(e.at) filter (where e.type = 'succeeded')
                            - min(e.at) filter (where e.type = 'deferred')),
           j.task_name = 'running:sync' or exists (
             select 1 from llm_call l where l.job_id = j.id and l.outcome = 'ok')
    from procrastinate_jobs j join procrastinate_events e on e.job_id = j.id
    where j.task_name = any(:tasks) and j.status = 'succeeded'
    group by j.id, j.task_name
    having min(e.at) filter (where e.type = 'deferred') >= :since
    """
)


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def p90(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, round(0.9 * len(ordered)) - 1)]


def timing(name: str, durations: list[float], target_s: int, failed: int = 0) -> Check:
    aside = f" ; {failed} échec(s) non compté(s)" if failed else ""
    if len(durations) < MIN_SAMPLES:
        return Check(
            name, False, f"{len(durations)} mesure(s), il en faut {MIN_SAMPLES}{aside}"
        )
    worst = p90(durations)
    detail = (
        f"{len(durations)} mesures, médiane {statistics.median(durations):.0f} s,"
        f" 90 % sous {worst:.0f} s, max {max(durations):.0f} s"
        f" (cible {target_s} s){aside}"
    )
    return Check(name, worst <= target_s, detail)


def failure_limits(p: Parameters) -> Check:
    ok = p.llm_feedback_cycle_s == 90 and p.llm_plan_cycle_s == 300
    return Check(
        "Échecs affichés à 90 s et 5 min",
        ok,
        f"avis {p.llm_feedback_cycle_s} s, Plan {p.llm_plan_cycle_s} s",
    )


def history_guards(p: Parameters) -> Check:
    """tools/guards.py turns them off on an account without Courses: never at launch."""
    return Check(
        "Garde-fous d'historique",
        p.history_guards and p.comeback_rules,
        "actifs"
        if p.history_guards and p.comeback_rules
        else "éteints : tools/guards.py on",
    )


def backup(view: BackupView) -> Check:
    if view.state is BackupState.OK:
        return Check(
            "Sauvegarde", True, f"dernière le {view.last_success_at:%d/%m %H:%M}"
        )
    cause = view.cause or "aucune sauvegarde"
    return Check("Sauvegarde", False, f"en échec : {cause}")


def restore(restored_on: date | None, today: date) -> Check:
    name = "Restauration sur instance vierge"
    if restored_on is None:
        return Check(name, False, "pas d'essai noté (--restored-on)")
    if restored_on > today:
        return Check(name, False, "date dans le futur")
    if today - restored_on > timedelta(days=WINDOW_DAYS):
        return Check(name, False, f"essai du {restored_on}, plus de {WINDOW_DAYS} j")
    return Check(name, True, f"réussie le {restored_on}")


def ci(version: str | None) -> Check:
    if not version:
        return Check("CI verte", False, "version non confirmée (--ci-green)")
    return Check("CI verte", True, f"pour {version}")


def duckdb_decision(decision: str | None, version: str, today: date) -> Check:
    """AR68: DuckDB 2.0 done after a verified backup, or its report noted again."""
    name = "Décision DuckDB 2.0"
    if int(version.split(".")[0]) >= 2:
        return Check(name, True, f"migration faite (DuckDB {version})")
    if decision is None:
        if today <= DUCKDB_DEADLINE:
            return Check(name, True, f"à décider d'ici le {DUCKDB_DEADLINE}")
        return Check(name, False, f"non décidée, échéance {DUCKDB_DEADLINE} passée")
    parts = decision.split(":", 2)
    if len(parts) != 3 or parts[0] != "report" or not parts[2].strip():
        return Check(name, False, "format attendu : report:AAAA-MM-JJ:raison")
    try:
        new_date = date.fromisoformat(parts[1])
    except ValueError:
        return Check(name, False, "date de report illisible")
    if new_date <= today:
        return Check(name, False, f"report échu le {new_date} : à réexaminer")
    return Check(name, True, f"reportée au {new_date} : {parts[2].strip()}")


def report(checks: list[Check]) -> tuple[str, bool]:
    lines = [f"{'✅' if c.ok else '⛔'} {c.name} : {c.detail}" for c in checks]
    blocking = [c.name for c in checks if not c.ok]
    if blocking:
        lines.append("Lancement en attente : " + ", ".join(blocking) + ".")
    else:
        lines.append("Lancement autorisé.")
    return "\n".join(lines), not blocking


def durations(
    engine: Engine, since: datetime
) -> tuple[dict[str, list[float]], dict[str, int]]:
    """The seconds of each job that gave its result, and how many gave none."""
    found: dict[str, list[float]] = {task: [] for task in TIMED}
    failed = dict.fromkeys(TIMED, 0)
    with engine.connect() as c:
        for task, seconds, answered in c.execute(
            DURATIONS, {"tasks": list(TIMED), "since": since}
        ):
            if not answered:
                failed[task] += 1
            elif seconds is not None:
                found[task].append(float(seconds))
    return found, failed


def main() -> int:
    from running.adapters.clock.system import SystemClock
    from running.adapters.persistence.athletes import SqlAthletes
    from running.adapters.persistence.database import create_app_engine
    from running.adapters.persistence.store import SqlStore
    from running.application.backup import backup_status
    from running.application.parameters import current_parameters
    from running.bootstrap.settings import database

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--restored-on", type=date.fromisoformat)
    parser.add_argument("--ci-green")
    parser.add_argument("--duckdb")
    args = parser.parse_args()
    clock = SystemClock()
    now = clock.now()
    engine = create_app_engine(database())
    store = SqlStore(engine)
    athlete_id = SqlAthletes(engine).the_only_one(now)
    with store.transaction() as tx:
        _, p = current_parameters(tx, athlete_id, now)
    measured, failed = durations(engine, now - timedelta(days=WINDOW_DAYS))
    checks = [timing(TIMED[t][0], measured[t], TIMED[t][1], failed[t]) for t in TIMED]
    checks += [
        failure_limits(p),
        history_guards(p),
        backup(backup_status(store, clock, p)),
        restore(args.restored_on, now.date()),
        ci(args.ci_green),
        duckdb_decision(args.duckdb, duckdb.__version__, now.date()),
    ]
    text_report, ok = report(checks)
    print(text_report)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
