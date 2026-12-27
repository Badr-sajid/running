"""The bronze layer: raw intervals.icu facts, appended by the ingestion only (AD-15)."""

import json
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any

import duckdb

ACTIVITIES = "lake.bronze.intervals__activities"
STREAMS = "lake.bronze.intervals__streams"
WELLNESS = "lake.bronze.intervals__wellness"
SPORT_SETTINGS = "lake.bronze.intervals__sport_settings"
# An activity listed before, missing from a later listing of its days (source_deleted).
ABSENCES = "lake.bronze.intervals__activity_absences"

_FETCHED = "fetched_at TIMESTAMPTZ NOT NULL"
_TABLES = {
    ACTIVITIES: f"icu_activity_id VARCHAR NOT NULL, {_FETCHED}, raw JSON",
    STREAMS: f"icu_activity_id VARCHAR NOT NULL, {_FETCHED}, raw JSON",
    WELLNESS: f"day VARCHAR NOT NULL, {_FETCHED}, raw JSON",
    SPORT_SETTINGS: f"{_FETCHED}, raw JSON",
    ABSENCES: f"icu_activity_id VARCHAR NOT NULL, {_FETCHED}",
}


def ensure_bronze(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute("CREATE SCHEMA IF NOT EXISTS lake.bronze")
    for table, columns in _TABLES.items():
        connection.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")


def append_activities(
    connection: duckdb.DuckDBPyConnection,
    fetched_at: datetime,
    activities: Iterable[Mapping[str, Any]],
) -> int:
    """Append one row per activity, as fetched; returns the number of rows appended."""
    rows = [(str(a["id"]), fetched_at, json.dumps(a)) for a in activities]
    _in_one_transaction(connection, [(ACTIVITIES, rows)])
    return len(rows)


def _in_one_transaction(
    connection: duckdb.DuckDBPyConnection, inserts: list[tuple[str, list[tuple]]]
) -> None:
    """One transaction for everything: each commit is a DuckLake snapshot, written to
    the Postgres catalog, so committing row by row is very slow."""
    inserts = [(table, rows) for table, rows in inserts if rows]
    if not inserts:
        return
    connection.begin()
    try:
        for table, rows in inserts:
            marks = ", ".join("?" * len(rows[0]))
            connection.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
    except BaseException:
        connection.rollback()
        raise
    connection.commit()


class LakeBronze:
    def __init__(self, connection: duckdb.DuckDBPyConnection) -> None:
        self._connection = connection
        ensure_bronze(connection)

    def append(
        self,
        fetched_at: datetime,
        *,
        activities: Sequence[Mapping[str, Any]] = (),
        streams: Sequence[Mapping[str, Any]] = (),
        wellness: Sequence[Mapping[str, Any]] = (),
        sport_settings: Sequence[Mapping[str, Any]] = (),
        absent_activity_ids: Sequence[str] = (),
    ) -> None:
        _in_one_transaction(
            self._connection,
            [
                (
                    ACTIVITIES,
                    [(str(a["id"]), fetched_at, json.dumps(a)) for a in activities],
                ),
                (
                    STREAMS,
                    [
                        (str(s["icu_activity_id"]), fetched_at, json.dumps(s))
                        for s in streams
                    ],
                ),
                (
                    WELLNESS,
                    [(str(w["id"]), fetched_at, json.dumps(w)) for w in wellness],
                ),
                (SPORT_SETTINGS, [(fetched_at, json.dumps(s)) for s in sport_settings]),
                (ABSENCES, [(i, fetched_at) for i in absent_activity_ids]),
            ],
        )
