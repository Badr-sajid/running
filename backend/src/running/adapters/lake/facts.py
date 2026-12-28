"""Reading gold through DuckLake, read-only (AD-2): interface models only (AD-26)."""

import threading
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

import duckdb

from running.application.ports.facts import (
    BestEffort,
    LoadDay,
    ReceivedRun,
    RestDay,
    RunDay,
    RunSummary,
)
from running.domain.compliance import RunLap
from running.domain.run_chart import RunSeries

GOLD = "lake.gold"


class LakeFacts:
    """Both families of the Facts port. A decision use case is only given it typed as
    DecisionFacts; the CI checks that no decision use case reads descriptive facts."""

    def __init__(self, connect: Callable[[], duckdb.DuckDBPyConnection]) -> None:
        self._connect = connect
        self._connection: duckdb.DuckDBPyConnection | None = None
        self._lock = threading.Lock()

    def _rows(self, sql: str, *params: Any) -> list[tuple]:
        with self._lock:
            if self._connection is None:
                self._connection = self._connect()
            try:
                return self._connection.execute(sql, list(params)).fetchall()
            except duckdb.CatalogException:
                return []  # gold not built yet: no fact
            except duckdb.Error:
                self._connection = None  # reconnect on the next read
                raise

    # decision facts
    def best_efforts(self, since: date) -> list[BestEffort]:
        rows = self._rows(
            f"SELECT icu_activity_id, day, distance_m, time_s, basis"
            f" FROM {GOLD}.gold_best_effort WHERE day >= ? ORDER BY day, distance_m",
            since,
        )
        return [BestEffort(*row) for row in rows]

    def streams_cover_since(self) -> date | None:
        rows = self._rows(
            f"SELECT min(day) FROM {GOLD}.gold_run"
            " WHERE has_streams AND NOT source_deleted"
        )
        return rows[0][0] if rows else None

    def rest_days(self, since: date) -> list[RestDay]:
        rows = self._rows(
            f"SELECT day, resting_hr, sleep_s FROM {GOLD}.gold_daily_rest"
            " WHERE day >= ? ORDER BY day",
            since,
        )
        return [RestDay(*row) for row in rows]

    def hr_zone_bounds(self) -> tuple[int, ...]:
        rows = self._rows(f"SELECT hr_zone_bounds FROM {GOLD}.gold_hr_zones")
        return tuple(rows[0][0] or ()) if rows else ()

    def latest_run(self) -> ReceivedRun | None:
        rows = self._rows(
            f"SELECT icu_activity_id, started_at, distance_m, moving_time_s"
            f" FROM {GOLD}.gold_run WHERE NOT source_deleted"
            " ORDER BY started_at DESC LIMIT 1"
        )
        return ReceivedRun(*rows[0]) if rows else None

    def runs(self, since: date) -> list[RunDay]:
        rows = self._rows(
            f"SELECT day, distance_m FROM {GOLD}.gold_run"
            " WHERE day >= ? AND NOT source_deleted ORDER BY day",
            since,
        )
        return [RunDay(day, int(distance or 0)) for day, distance in rows]

    def run(self, icu_activity_id: str) -> RunSummary | None:
        rows = self._rows(
            f"SELECT icu_activity_id, started_at, distance_m, moving_time_s,"
            f" average_hr, gap_m_per_s, gap_model FROM {GOLD}.gold_run"
            " WHERE icu_activity_id = ?",
            icu_activity_id,
        )
        if not rows:
            return None
        i, started, distance, moving, hr, gap, model = rows[0]
        return RunSummary(
            i, started, int(distance or 0), int(moving or 0), hr, _pace(gap), model
        )

    def series(self, icu_activity_id: str) -> RunSeries | None:
        rows = self._rows(
            f"SELECT time_s, distance_m, heartrate, gap_m_per_s"
            f" FROM {GOLD}.gold_run_series WHERE icu_activity_id = ?",
            icu_activity_id,
        )
        if not rows:
            return None
        time_s, distance, hr, gap = rows[0]
        return RunSeries(
            tuple(time_s or ()),
            tuple(d or 0.0 for d in (distance or ())),
            tuple(h or 0 for h in (hr or ())),
            tuple(g or 0.0 for g in (gap or ())),
        )

    def run_summaries(self, since: date) -> list[RunSummary]:
        rows = self._rows(
            f"SELECT icu_activity_id, started_at, distance_m, moving_time_s,"
            f" average_hr, gap_m_per_s, gap_model FROM {GOLD}.gold_run"
            " WHERE started_at >= ? AND NOT source_deleted ORDER BY started_at",
            since,
        )
        return [
            RunSummary(
                i, started, int(distance or 0), int(moving or 0), hr, _pace(gap), model
            )
            for i, started, distance, moving, hr, gap, model in rows
        ]

    def laps(self, icu_activity_id: str) -> list[RunLap]:
        rows = self._rows(
            f"SELECT moving_time_s, distance_m, average_hr, gap_m_per_s, heartrate,"
            f" time_s FROM {GOLD}.gold_lap WHERE icu_activity_id = ?"
            " ORDER BY lap_index",
            icu_activity_id,
        )
        return [
            RunLap(
                int(moving or 0),
                float(distance or 0.0),
                hr,
                _pace(gap),
                tuple(h or 0 for h in (heartrate or ())),
                tuple(time_s or ()),
            )
            for moving, distance, hr, gap, heartrate, time_s in rows
        ]

    def received_runs(self, since: datetime) -> list[ReceivedRun]:
        rows = self._rows(
            f"SELECT icu_activity_id, started_at, distance_m, moving_time_s"
            f" FROM {GOLD}.gold_run WHERE started_at >= ? AND NOT source_deleted"
            " ORDER BY started_at",
            since,
        )
        return [
            ReceivedRun(i, started, int(distance or 0), int(moving or 0))
            for i, started, distance, moving in rows
        ]

    def activity_ids(self, oldest: date, newest: date) -> set[str]:
        rows = self._rows(
            f"SELECT icu_activity_id FROM {GOLD}.gold_run"
            " WHERE day BETWEEN ? AND ? AND NOT source_deleted",
            oldest,
            newest,
        )
        return {row[0] for row in rows}

    # descriptive facts

    def temperature_c(self, icu_activity_id: str) -> float | None:
        rows = self._rows(
            f"SELECT weather_temp_c FROM {GOLD}.gold_run_context"
            " WHERE icu_activity_id = ?",
            icu_activity_id,
        )
        return rows[0][0] if rows else None

    def load_days(self, since: date) -> list[LoadDay]:
        rows = self._rows(
            f"SELECT day, load, ctl, form FROM {GOLD}.gold_daily_load"
            " WHERE day >= ? ORDER BY day",
            since,
        )
        return [LoadDay(*row) for row in rows]


def _pace(m_per_s: float | None) -> int | None:
    """A speed of intervals.icu as a pace in s/km; none for a missing or zero one."""
    return round(1000 / m_per_s) if m_per_s else None
