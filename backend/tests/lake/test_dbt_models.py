"""The dbt models on a local DuckLake (file catalog, no Postgres), with synthetic runs.

dbt takes a few seconds to start: these tests run once, on one shared lake. Each build
runs in a child process: dbt keeps a file catalog open as long as its process lives.
"""

import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest

from running.adapters.lake.bronze import LakeBronze

DBT_PROJECT = str(Path(__file__).parents[3] / "data/dbt")
EARLY = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
LATE = datetime(2026, 12, 2, 8, 0, tzinfo=UTC)


def constant_run(metres: int, speed: float, gap_speed: float | None) -> dict:
    """1 s samples at a constant speed: a known time for every distance."""
    seconds = int(metres / speed)
    streams = {
        "time": list(range(seconds + 1)),
        "distance": [i * speed for i in range(seconds + 1)],
        "heartrate": [150] * (seconds + 1),
    }
    if gap_speed is not None:
        streams["ga_velocity"] = [gap_speed] * (seconds + 1)
    return streams


def activity(icu_id: str, day: str, distance: int, **extra: object) -> dict:
    return {
        "id": icu_id,
        "type": "Run",
        "start_date_local": f"{day}T07:30:00",
        "distance": distance,
        "moving_time": 900,
        "icu_training_load": 40,
        "average_weather_temp": 8.5,
        "icu_power_hr": 1.2,  # excluded signals: must never leave bronze
        "average_stride": 1.1,
        **extra,
    }


def build(catalog: Path, data: str) -> None:
    script = (
        "import sys;"
        "from running.adapters.lake.dbt import DbtTransformer;"
        "from running.application.history_import import SOURCES;"
        "DbtTransformer(sys.argv[1], target='test').build(SOURCES)"
    )
    env = os.environ | {"LAKE_TEST_CATALOG": str(catalog), "LAKE_DATA_PATH": data}
    subprocess.run([sys.executable, "-c", script, DBT_PROJECT], env=env, check=True)


@pytest.fixture(scope="module")
def lake(tmp_path_factory: pytest.TempPathFactory):
    folder = tmp_path_factory.mktemp("lake")
    catalog, data = folder / "catalog.ducklake", f"{folder}/data/"

    def connect(path: Path) -> duckdb.DuckDBPyConnection:
        connection = duckdb.connect()
        connection.execute("INSTALL ducklake")
        connection.execute("LOAD ducklake")
        connection.execute(f"ATTACH 'ducklake:{path}' AS lake (DATA_PATH '{data}')")
        return connection

    writer = connect(catalog)
    bronze = LakeBronze(writer)
    first = activity("i1", "2026-11-20", 3000, gap=4.2)
    bronze.append(
        EARLY,
        activities=[
            first,
            activity("i2", "2026-11-25", 5000),
            activity("i3", "2026-11-26", 1),
        ],
        streams=[
            {
                "icu_activity_id": "i1",
                **constant_run(3000, 4.0, 5.0),
                "laps": [
                    {
                        "start_index": 0,
                        "end_index": 250,
                        "moving_time": 250,
                        "distance": 1000.0,
                        "average_heartrate": 150,
                        "gap": 5.0,
                    },
                    {
                        "start_index": 250,
                        "end_index": 750,
                        "moving_time": 500,
                        "distance": 2000.0,
                        "average_heartrate": 150,
                        "gap": 5.0,
                    },
                ],
            },
            {"icu_activity_id": "i2", **constant_run(5000, 4.0, None)},
        ],
        wellness=[
            {
                "id": "2026-11-25",
                "restingHR": 50,
                "sleepSecs": 25000,
                "ctl": 30.0,
                "atl": 35.0,
                "hrv": 70,
                "vo2max": 55,
                "sleepScore": 80,
            },
            {
                "id": "2026-11-26",
                "restingHR": None,
                "sleepSecs": None,
                "ctl": 31.0,
                "atl": 33.0,
            },
        ],
        sport_settings=[
            {
                "hr_zones": [120, 150, 160, 180, 195],
                "lthr": 176,
                "gap_model": "STRAVA_RUN",
                "threshold_pace": 3.7,
            }
        ],
    )
    writer.close()
    build(catalog, data)
    # A later sync: i1 edited, i2's streams fetched again (now 5 m/s), i3 deleted in
    # intervals.icu. The incremental build only computes i2 again.
    writer = connect(catalog)
    LakeBronze(writer).append(
        LATE,
        activities=[
            {**first, "distance": 3001},
            # Another sport without a distance: kept in silver, never a run.
            {**activity("i4", "2026-11-29", 0, type="VirtualRide"), "distance": None},
        ],
        streams=[{"icu_activity_id": "i2", **constant_run(5000, 5.0, None)}],
        absent_activity_ids=["i3"],
    )
    writer.close()
    build(catalog, data)
    reader = connect(catalog)
    yield reader
    reader.close()


def rows(lake: duckdb.DuckDBPyConnection, sql: str) -> list[tuple]:
    return lake.execute(sql).fetchall()


def test_best_efforts_are_exact_on_a_run_of_known_times(lake) -> None:
    efforts = dict(
        ((icu, basis, metres), time)
        for icu, basis, metres, time in rows(
            lake,
            "SELECT icu_activity_id, basis, distance_m, time_s"
            " FROM lake.gold.gold_best_effort",
        )
    )

    assert efforts[("i1", "real", 1000)] == 250  # 4 m/s
    assert efforts[("i1", "real", 3000)] == 750
    assert efforts[("i1", "gap", 1000)] == 200  # 5 m/s in GAP
    assert efforts[("i2", "real", 5000)] == 1000  # its second fetch replaced the first
    assert ("i1", "real", 5000) not in efforts  # longer than the run


def test_each_effort_exists_once_after_an_incremental_build(lake) -> None:
    # i1: 400 m to 3 km, real and GAP (10); i2: 400 m to 5 km, real only (6).
    assert rows(
        lake,
        "SELECT icu_activity_id, count(*), count(DISTINCT (distance_m, basis)),"
        " min(fetched_at) = max(fetched_at), max(fetched_at)"
        " FROM lake.silver.silver_best_effort GROUP BY ALL ORDER BY 1",
    ) == [("i1", 10, 10, True, EARLY), ("i2", 6, 6, True, LATE)]


def test_a_run_without_gap_has_no_gap_series(lake) -> None:
    assert rows(
        lake,
        "SELECT count(*) FROM lake.gold.gold_best_effort"
        " WHERE icu_activity_id = 'i2' AND basis = 'gap'",
    ) == [(0,)]


def test_an_activity_received_twice_exists_once_in_its_latest_version(lake) -> None:
    assert rows(
        lake, "SELECT distance_m FROM lake.gold.gold_run WHERE icu_activity_id = 'i1'"
    ) == [(3001,)]


def test_another_sport_without_a_distance_is_kept_but_never_a_run(lake) -> None:
    assert rows(
        lake,
        "SELECT activity_type, distance_m FROM lake.silver.silver_activity"
        " WHERE icu_activity_id = 'i4'",
    ) == [("VirtualRide", None)]
    assert rows(
        lake, "SELECT count(*) FROM lake.gold.gold_run WHERE icu_activity_id = 'i4'"
    ) == [(0,)]


def test_a_deleted_activity_is_marked_and_leaves_the_series(lake) -> None:
    assert rows(
        lake,
        "SELECT source_deleted FROM lake.gold.gold_run WHERE icu_activity_id = 'i3'",
    ) == [(True,)]
    assert rows(
        lake,
        "SELECT count(*) FROM lake.gold.gold_best_effort WHERE icu_activity_id = 'i3'",
    ) == [(0,)]


def test_a_day_without_a_rest_measure_stays_empty(lake) -> None:
    assert rows(
        lake,
        "SELECT day::varchar, resting_hr, sleep_s FROM lake.gold.gold_daily_rest"
        " ORDER BY day",
    ) == [("2026-11-25", 50, 25000), ("2026-11-26", None, None)]


def test_load_ctl_and_form_are_in_the_descriptive_model(lake) -> None:
    assert rows(
        lake,
        "SELECT load, ctl, form FROM lake.gold.gold_daily_load"
        " WHERE day = '2026-11-25'",
    ) == [(40, 30.0, -5.0)]


def test_hr_zones_come_from_the_run_settings(lake) -> None:
    assert rows(lake, "SELECT hr_zone_bounds FROM lake.gold.gold_hr_zones") == [
        ([120, 150, 160, 180, 195],)
    ]


def test_excluded_signals_never_leave_bronze(lake) -> None:
    columns = {
        name.lower()
        for (name,) in rows(
            lake,
            "SELECT column_name FROM information_schema.columns"
            " WHERE table_catalog = 'lake' AND table_schema IN ('silver', 'gold')",
        )
    }
    banned = (
        "power",
        "watt",
        "vo2",
        "hrv",
        "stride",
        "cadence",
        "sleep_score",
        "sleepscore",
        "threshold_pace",
    )
    assert not [c for c in columns if any(b in c for b in banned)]


def test_each_lap_carries_its_own_slice_of_the_streams(lake) -> None:
    assert rows(
        lake,
        "SELECT lap_index, moving_time_s, distance_m, len(heartrate), time_s[1],"
        " gap_m_per_s FROM lake.gold.gold_lap WHERE icu_activity_id = 'i1'"
        " ORDER BY lap_index",
    ) == [(0, 250, 1000.0, 250, 0, 5.0), (1, 500, 2000.0, 500, 250, 5.0)]
    # A run fetched without laps has none, and a deleted run leaves the model.
    assert rows(
        lake, "SELECT count(*) FROM lake.gold.gold_lap WHERE icu_activity_id <> 'i1'"
    ) == [(0,)]


def test_the_run_series_keeps_the_streams_as_measured(lake) -> None:
    (row,) = rows(
        lake,
        "SELECT len(time_s), len(heartrate), len(distance_m), len(gap_m_per_s)"
        " FROM lake.gold.gold_run_series WHERE icu_activity_id = 'i1'",
    )
    assert len(set(row)) == 1 and row[0] > 0
