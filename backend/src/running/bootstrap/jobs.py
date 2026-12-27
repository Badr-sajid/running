import procrastinate
from sqlalchemy import Engine

from running.adapters.jobs.procrastinate_jobs import ProcrastinateJobs
from running.bootstrap.settings import conninfo


def jobs(engine: Engine) -> ProcrastinateJobs:
    """Enqueues by task name, from synchronous code (api, and tasks chaining a job)."""
    app = procrastinate.App(
        connector=procrastinate.SyncPsycopgConnector(conninfo=conninfo(engine))
    )
    app.open()
    return ProcrastinateJobs(app, engine)
