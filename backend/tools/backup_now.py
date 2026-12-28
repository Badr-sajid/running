"""Queue a backup now, under the lake lock like the nightly one (story 4.14).

For the first check after setting restic up, and before a risky change (AR68). From
the worker container; the worker runs it after the current lake job:

    docker compose exec worker /app/.venv/bin/python tools/backup_now.py

The result shows on the Synchro screen (Sauvegarde) a minute later.
"""

from procrastinate.exceptions import AlreadyEnqueued

from running.adapters.clock.system import SystemClock
from running.adapters.jobs import names
from running.adapters.persistence.database import create_app_engine
from running.bootstrap.jobs import jobs
from running.bootstrap.settings import database


def main() -> None:
    app = jobs(create_app_engine(database()))._app
    try:
        job = app.configure_task(
            names.BACKUP,
            queue=names.LAKE_QUEUE,
            lock=names.LAKE_LOCK,
            queueing_lock=names.BACKUP,
        ).defer(timestamp=int(SystemClock().now().timestamp()))
        print(f"Sauvegarde demandée (tâche {job}).")
    except AlreadyEnqueued:
        print("Une sauvegarde attend déjà son tour.")
    finally:
        app.close()


if __name__ == "__main__":
    main()
