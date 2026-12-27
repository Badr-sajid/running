"""Trial sync of story 1.4 (OQ-2, AR71): does this server turn Courses into facts fast?

Loads a synthetic history into bronze, runs dbt, then times several syncs of one new
Course, and checks the story's criteria:
  - bronze -> silver -> gold, and gold readable from Python;
  - a second dbt build succeeds and the model files sit at their own path;
  - dbt cannot write into `app`;
  - dbt start-up, total duration and peak memory, against NFR9's 30 s.

Synthetic data only: every row it writes has an id starting with "trial-", and it
deletes them at the end unless --keep. Runs in the backend container:

    docker compose -f deploy/compose.yaml --profile trial run --rm lake-trial
"""

import argparse
import resource
import sys
import time
from datetime import datetime, timedelta
from typing import Any

import duckdb
from pydantic import SecretStr
from pydantic_settings import BaseSettings

from running.adapters.clock.system import SystemClock
from running.adapters.lake.bronze import ACTIVITIES, append_activities, ensure_bronze
from running.adapters.lake.connection import LakeSettings, open_lake

TRIAL_PREFIX = "trial-"
NFR9_BUDGET_S = 30.0
FALLBACK_TRIGGER_S = 20.0


class Settings(BaseSettings):
    database_host: str = "postgres"
    lake_db_password: SecretStr
    dbt_db_password: SecretStr
    lake_data_path: str = "/data/lake/"
    dbt_project_dir: str = "/app/dbt"


def synthetic_activity(n: int, version: int = 1) -> dict[str, Any]:
    """A plausible run; a later version of the same id changes its distance."""
    started = datetime(2024, 1, 1, 7, 0) + timedelta(days=n % 700, minutes=n % 300)
    return {
        "id": f"{TRIAL_PREFIX}{n}",
        "type": "Run",
        "start_date_local": started.isoformat(),
        "distance": 5000 + (n * 37) % 15000 + version,
        "moving_time": 1500 + (n * 13) % 5000,
        "average_heartrate": 120 + n % 50,
    }


def peak_memory_mib() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Linux reports kibibytes, macOS bytes.
    return peak / 1024 if sys.platform != "darwin" else peak / 1024 / 1024


class Trial:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.lake = LakeSettings(
            host=settings.database_host,
            user="lake_rw",
            password=settings.lake_db_password.get_secret_value(),
        )
        self.failures = 0
        start = time.monotonic()
        from dbt.cli.main import dbtRunner  # noqa: PLC0415  # timed: part of dbt's start-up

        self.dbt_import_s = time.monotonic() - start
        self.dbt = dbtRunner()

    def check(self, ok: bool, label: str) -> None:
        print(f"  {'✅' if ok else '❌'} {label}")
        self.failures += not ok

    def write(self, activities: list[dict[str, Any]]) -> float:
        start = time.monotonic()
        with open_lake(self.lake, data_path=self.settings.lake_data_path) as lake:
            ensure_bronze(lake)
            append_activities(lake, SystemClock().now(), activities)
        return time.monotonic() - start

    def delete_trial_rows(self) -> None:
        with open_lake(self.lake, data_path=self.settings.lake_data_path) as lake:
            ensure_bronze(lake)
            lake.execute(
                f"DELETE FROM {ACTIVITIES} WHERE icu_activity_id LIKE ?",
                [TRIAL_PREFIX + "%"],
            )

    def dbt_build(self) -> tuple[float, float]:
        """Runs dbt build; returns (total, start-up) seconds, start-up being the time
        not spent in the models and tests themselves."""
        project = self.settings.dbt_project_dir
        start = time.monotonic()
        result = self.dbt.invoke(
            ["--quiet", "build", "--project-dir", project, "--profiles-dir", project]
        )
        total = time.monotonic() - start
        if not result.success:
            raise SystemExit(
                f"dbt build failed: {result.exception or 'see the log above'}"
            )
        nodes = sum(r.execution_time for r in result.result.results)
        return total, total - nodes

    def read_gold(self) -> tuple[int, int]:
        with open_lake(self.lake, read_only=True) as lake:
            # Only the trial's own rows: the lake may already hold real Courses.
            runs = lake.sql(
                "SELECT count(*) FROM lake.gold.gold_run WHERE icu_activity_id LIKE ?",
                params=[TRIAL_PREFIX + "%"],
            )
            ids = lake.sql(
                f"SELECT count(DISTINCT icu_activity_id) FROM {ACTIVITIES}"
                " WHERE icu_activity_id LIKE ?",
                params=[TRIAL_PREFIX + "%"],
            )
            return int(runs.fetchone()[0]), int(ids.fetchone()[0])

    def model_paths(self) -> list[tuple[str, str, str]]:
        meta = "__ducklake_metadata_lake"
        with open_lake(self.lake, read_only=True) as lake:
            return lake.sql(
                f"""
                SELECT s.schema_name, t.table_name,
                       coalesce(s.path, '') || coalesce(t.path, '') || f.path
                FROM {meta}.ducklake_data_file f
                JOIN {meta}.ducklake_table t USING (table_id)
                JOIN {meta}.ducklake_schema s USING (schema_id)
                WHERE f.end_snapshot IS NULL AND t.end_snapshot IS NULL
                  AND s.end_snapshot IS NULL AND s.schema_name IN ('silver', 'gold')
                """
            ).fetchall()

    def dbt_cannot_write_app(self) -> None:
        project = self.settings.dbt_project_dir
        result = self.dbt.invoke(
            [
                "--quiet",
                "run-operation",
                "try_write_app",
                "--project-dir",
                project,
                "--profiles-dir",
                project,
            ]
        )
        self.check(
            not result.success,
            "dbt refusé en écriture dans app (attache en lecture seule)",
        )
        # Without DuckDB's read-only flag, Postgres itself must refuse the role.
        connection = duckdb.connect()
        connection.execute("LOAD postgres")
        password = self.settings.dbt_db_password.get_secret_value().replace("'", "''")
        connection.execute(
            f"ATTACH 'dbname=app host={self.settings.database_host} user=dbt_ro_app"
            f" password={password}' AS app (TYPE postgres)"
        )
        try:
            connection.execute("CREATE TABLE app.public.dbt_intrusion (i INTEGER)")
            refused = False
        except duckdb.Error as error:
            refused = "permission denied" in str(error)
        self.check(
            refused, "dbt_ro_app refusé par Postgres lui-même (permission denied)"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--history", type=int, default=2000, help="synthetic Courses")
    parser.add_argument("--syncs", type=int, default=5, help="syncs of one new Course")
    parser.add_argument("--keep", action="store_true", help="keep the synthetic rows")
    args = parser.parse_args()

    trial = Trial(Settings())  # type: ignore[call-arg]  # values come from the environment
    print(f"Import de dbt : {trial.dbt_import_s:.1f} s")
    trial.delete_trial_rows()

    print(f"1. Historique : {args.history} Courses, chacune lue deux fois")
    history = [synthetic_activity(n) for n in range(args.history)]
    write_s = trial.write(history)
    write_s += trial.write(
        [synthetic_activity(n, version=2) for n in range(args.history)]
    )
    first_total, first_startup = trial.dbt_build()
    print(f"  écriture bronze {write_s:.1f} s, premier dbt build {first_total:.1f} s")
    runs, ids = trial.read_gold()
    trial.check(
        runs == ids == args.history,
        f"gold lu depuis Python : {runs} Courses, {ids} uniques",
    )

    print("2. Deuxième dbt build et chemins des modèles")
    trial.dbt_build()
    paths = trial.model_paths()
    trial.check(
        bool(paths), f"{len(paths)} fichiers Parquet actifs dans silver et gold"
    )
    misplaced = [
        p for s, t, p in paths if "__dbt_tmp" in p or not p.startswith(f"{s}/{t}/")
    ]
    trial.check(not misplaced, "chaque fichier sous <schéma>/<table>/, sans __dbt_tmp")
    for path in misplaced:
        print(f"     mal placé : {path}")

    print("3. Droits")
    trial.dbt_cannot_write_app()

    print(f"4. {args.syncs} synchros d'une nouvelle Course")
    timings = []
    for i in range(args.syncs):
        write_s = trial.write([synthetic_activity(args.history + i)])
        build_s, startup_s = trial.dbt_build()
        timings.append((write_s + build_s, startup_s))
        print(
            f"  synchro {i + 1} : {write_s + build_s:.1f} s,"
            f" dont démarrage de dbt {startup_s:.1f} s"
        )
    runs, _ = trial.read_gold()
    trial.check(runs == args.history + args.syncs, f"gold à jour : {runs} Courses")

    worst = max(t for t, _ in timings)
    print("Mesures")
    print(
        f"  démarrage de dbt : import {trial.dbt_import_s:.1f} s,"
        f" puis {first_startup:.1f} s"
        f" au premier build et {min(s for _, s in timings):.1f} s ensuite"
    )
    print(f"  synchro d'une Course : {min(t for t, _ in timings):.1f} à {worst:.1f} s")
    print(f"  mémoire maximale du processus : {peak_memory_mib():.0f} Mio")
    trial.check(worst < NFR9_BUDGET_S, f"sous les {NFR9_BUDGET_S:.0f} s de NFR9")
    if worst > FALLBACK_TRIGGER_S:
        print(f"  ⚠️ plus de {FALLBACK_TRIGGER_S:.0f} s : tester un repli d'OQ-2")

    if not args.keep:
        trial.delete_trial_rows()
        trial.dbt_build()
        print("Lignes d'essai supprimées, silver et gold reconstruits.")
    return 1 if trial.failures else 0


if __name__ == "__main__":
    sys.exit(main())
