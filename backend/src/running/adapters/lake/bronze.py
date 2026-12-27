"""The bronze layer: raw intervals.icu facts, appended by the ingestion only (AD-15)."""

import json
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

import duckdb

ACTIVITIES = "lake.bronze.intervals__activities"


def ensure_bronze(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute("CREATE SCHEMA IF NOT EXISTS lake.bronze")
    connection.execute(
        f"CREATE TABLE IF NOT EXISTS {ACTIVITIES}"
        " (icu_activity_id VARCHAR NOT NULL, fetched_at TIMESTAMPTZ NOT NULL, raw JSON)"
    )


def append_activities(
    connection: duckdb.DuckDBPyConnection,
    fetched_at: datetime,
    activities: Iterable[Mapping[str, Any]],
) -> int:
    """Append one row per activity, as fetched; returns the number of rows appended.

    One transaction for the whole batch: each commit is a DuckLake snapshot, written to
    the Postgres catalog, so committing row by row is very slow.
    """
    rows = [(str(a["id"]), fetched_at, json.dumps(a)) for a in activities]
    if rows:
        connection.begin()
        try:
            connection.executemany(f"INSERT INTO {ACTIVITIES} VALUES (?, ?, ?)", rows)
        except BaseException:
            connection.rollback()
            raise
        connection.commit()
    return len(rows)
