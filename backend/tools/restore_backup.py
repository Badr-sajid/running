"""Restore a nightly backup on a blank instance (story 4.14, AR43).

In the worker container of the new instance, after `postgres` and `db-init` only
(roles and empty databases, no migration), with the same RESTIC_* variables:

    docker compose run --rm --no-deps worker \\
        /app/.venv/bin/python tools/restore_backup.py [--snapshot ID]

It refuses a database that already holds tables. It restores the dumps and the lake
files from restic, loads both databases, then counts what came back: compare with
the old instance (Profil, Plans, Courses).
"""

import argparse
import os
import shutil
import sys
from collections.abc import Mapping

from sqlalchemy import URL, Engine, create_engine, text

from running.adapters.backup.restic import (
    APP_DUMP,
    LAKE_DUMP,
    STAGING,
    TAG,
    Database,
    Runner,
    configured,
    run_command,
    step,
)
from running.adapters.lake.connection import open_lake
from running.application.ports.backup import ChoreFailed
from running.bootstrap.settings import database, lake_env

COUNTS = {
    "Profil": "select count(*) from runner_profile",
    "Plans": "select count(*) from plan",
    "Séances": "select count(*) from workout",
    "Courses rattachées": "select count(*) from run_attachment",
    "Ressentis": "select count(*) from feeling",
}


def engine(db: Database) -> Engine:
    return create_engine(
        URL.create(
            "postgresql+psycopg",
            username=db.user,
            password=db.password,
            host=db.host,
            port=db.port,
            database=db.name,
        )
    )


def blank(db: Database) -> bool:
    with engine(db).connect() as c:
        tables = c.execute(
            text("select count(*) from pg_tables where schemaname = 'public'")
        ).scalar_one()
    return tables == 0


def restore(
    app: Database,
    lake: Database,
    data_path: str,
    snapshot: str,
    env: Mapping[str, str],
    run: Runner = run_command,
) -> None:
    if not configured(env):
        raise ChoreFailed("NOT_CONFIGURED")
    shutil.rmtree(STAGING, ignore_errors=True)
    step(
        run,
        "DOWNLOAD_FAILED",
        [
            "restic",
            "restore",
            snapshot,
            f"--tag={TAG}",
            "--target=/",
            f"--include={STAGING}",
            f"--include={data_path}",
        ],
        env,
    )
    for db, file in ((app, APP_DUMP), (lake, LAKE_DUMP)):
        step(
            run,
            "LOAD_FAILED",
            db.restore(STAGING / file),
            {**env, "PGPASSWORD": db.password},
        )
    shutil.rmtree(STAGING, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--snapshot", default="latest")
    args = parser.parse_args()
    db, env = database(), lake_env()
    app = Database(
        db.database_host,
        db.database_port,
        db.database_name,
        db.database_user,
        db.database_password.get_secret_value(),
    )
    ls = env.settings()
    lake = Database(ls.host, ls.port, ls.database, ls.user, ls.password)
    if not (blank(app) and blank(lake)):
        print("Instance non vierge : restauration refusée.", file=sys.stderr)
        return 2
    try:
        restore(app, lake, env.lake_data_path, args.snapshot, os.environ)
    except ChoreFailed as failed:
        print(f"Échec : {failed.code} (détail dans le log ci-dessus)", file=sys.stderr)
        return 1
    with engine(app).connect() as c:
        for name, query in COUNTS.items():
            print(f"{name} : {c.execute(text(query)).scalar_one()}")
    with open_lake(ls, read_only=True) as lake_c:
        runs = lake_c.execute("select count(*) from lake.gold.gold_run").fetchone()
    print(f"Courses dans le lac : {runs[0] if runs else 0}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
