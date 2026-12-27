"""Composition root of the API (ADR 0002): the target of uvicorn.

uvicorn running.bootstrap.api:app --root-path /api
"""

from functools import cache
from uuid import UUID

from running.adapters.clock.system import SystemClock
from running.adapters.credentials.env import EnvCredentials
from running.adapters.intervals.client import IntervalsClient
from running.adapters.intervals.source import IntervalsSource
from running.adapters.lake.connection import open_lake
from running.adapters.lake.facts import LakeFacts
from running.adapters.persistence.athletes import SqlAthletes
from running.adapters.persistence.database import create_app_engine
from running.adapters.persistence.store import SqlStore
from running.api.app import Services, create_app
from running.bootstrap.jobs import jobs
from running.bootstrap.settings import database, lake_env

clock = SystemClock()
engine = create_app_engine(database())
athletes = SqlAthletes(engine)
lake = lake_env().settings()
facts = LakeFacts(lambda: open_lake(lake, read_only=True))
credentials = EnvCredentials()


@cache
def current_athlete() -> UUID:
    return athletes.the_only_one(clock.now())


@cache
def _jobs():
    return jobs(engine)


@cache
def source() -> IntervalsSource:
    # The api only reads intervals.icu to plan the import (first activity day).
    return IntervalsSource(
        IntervalsClient(credentials.intervals_api_key(current_athlete()))
    )


app = create_app(
    Services(
        athletes=athletes,
        clock=clock,
        current_athlete=current_athlete,
        store=SqlStore(engine),
        jobs=lambda: _jobs(),
        source=source,
        decision_facts=facts,
        descriptive_facts=facts,
    )
)
