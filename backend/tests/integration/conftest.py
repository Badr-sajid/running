"""A real Postgres, migrated to head; run with DATABASE_* set (the app_rw role):

    uv run --env-file .env pytest -m integration

The app tables are emptied for each test and given back their rows afterwards, so
these tests can run against a database that already holds data.
"""

import os

import pytest
from sqlalchemy import Engine, delete, insert

from running.adapters.persistence.database import DatabaseSettings, create_app_engine
from running.adapters.persistence.tables import metadata


@pytest.fixture
def engine() -> Engine:
    if "DATABASE_HOST" not in os.environ:
        pytest.skip("DATABASE_* not set")
    return create_app_engine(DatabaseSettings())  # type: ignore[call-arg]


@pytest.fixture
def empty_app(engine: Engine):
    tables = metadata.sorted_tables  # parents first
    with engine.begin() as connection:
        saved = {t: connection.execute(t.select()).mappings().all() for t in tables}
        for table in reversed(tables):
            connection.execute(delete(table))
    yield engine
    with engine.begin() as connection:
        for table in reversed(tables):
            connection.execute(delete(table))
        for table in tables:
            if saved[table]:
                connection.execute(insert(table), [dict(r) for r in saved[table]])
