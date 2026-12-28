"""Composition root of the worker (ADR 0002, AD-6).

python -m running.bootstrap.worker
"""

import logging
from functools import cache
from uuid import UUID

import procrastinate

from running.adapters.backup.restic import Database, ResticBackup
from running.adapters.clock.system import SystemClock
from running.adapters.credentials.env import EnvCredentials
from running.adapters.intervals.calendar import IntervalsCalendar
from running.adapters.intervals.client import IntervalsClient
from running.adapters.intervals.source import IntervalsSource
from running.adapters.lake.bronze import LakeBronze
from running.adapters.lake.connection import open_lake
from running.adapters.lake.dbt import DbtTransformer
from running.adapters.lake.facts import LakeFacts
from running.adapters.lake.maintenance import DuckLakeMaintenance
from running.adapters.llm.anthropic_llm import AnthropicLlm
from running.adapters.persistence.athletes import SqlAthletes
from running.adapters.persistence.database import create_app_engine
from running.adapters.persistence.store import SqlStore
from running.application.history_import import Reader
from running.application.publication import mark_disabled, mark_enabled
from running.bootstrap.jobs import jobs
from running.bootstrap.settings import conninfo, database, lake_env, publication
from running.domain.parameters import Parameters
from running.worker import tasks

# Leave room for the interactive queue while a lake job runs (AD-6).
CONCURRENCY = 3


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    clock = SystemClock()
    db = database()
    engine = create_app_engine(db)
    athletes = SqlAthletes(engine)
    env = lake_env()
    lake = env.settings()
    # Every lake writer gives the same absolute data path (ADR 0004).
    bronze = LakeBronze(open_lake(lake, data_path=env.lake_data_path))
    transformer = DbtTransformer(env.dbt_project_dir)
    facts = LakeFacts(lambda: open_lake(lake, read_only=True))
    credentials = EnvCredentials()

    @cache
    def reader(athlete_id: UUID) -> Reader:
        client = IntervalsClient(credentials.intervals_api_key(athlete_id))
        return Reader(IntervalsSource(client), bronze, transformer, facts)

    @cache
    def current_athlete() -> UUID:
        return athletes.the_only_one(clock.now())

    @cache
    def llm() -> AnthropicLlm:
        return AnthropicLlm()  # ANTHROPIC_API_KEY from the environment, on first use

    @cache
    def calendar(athlete_id: UUID) -> IntervalsCalendar:
        # One client for the worker's life, with its own rate limiter.
        return IntervalsCalendar(credentials.intervals_api_key(athlete_id))

    p = Parameters()
    backup = ResticBackup(
        Database(
            db.database_host,
            db.database_port,
            db.database_name,
            db.database_user,
            db.database_password.get_secret_value(),
        ),
        Database(lake.host, lake.port, lake.database, lake.user, lake.password),
        env.lake_data_path,
        p.backup_keep_days,
    )
    maintenance = DuckLakeMaintenance(
        lambda: open_lake(lake, data_path=env.lake_data_path),
        p.lake_snapshot_keep_days,
    )

    store = SqlStore(engine)
    enabled = publication().publication_enabled
    (mark_enabled if enabled else mark_disabled)(store, clock, current_athlete())
    tasks.configure(
        tasks.WorkerServices(
            store=store,
            jobs=jobs(engine),
            clock=clock,
            reader=reader,
            current_athlete=current_athlete,
            facts=facts,
            llm=llm,
            calendar=calendar,
            publication_enabled=enabled,
            backup=lambda: backup,
            maintenance=lambda: maintenance,
        )
    )
    app = procrastinate.App(
        connector=procrastinate.PsycopgConnector(conninfo=conninfo(engine))
    )
    app.add_tasks_from(tasks.tasks, namespace=tasks.NAMESPACE)
    app.run_worker(queues=["lake", "interactive"], concurrency=CONCURRENCY)


if __name__ == "__main__":
    main()
