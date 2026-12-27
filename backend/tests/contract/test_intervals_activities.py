"""Activity reads, against what intervals.icu returned for a synthetic run.

Recorded on 2026-12-27 on the test account: a TCX built to follow the test Séance,
uploaded the day it was planned, so intervals.icu paired them. Ids are anonymised and
the streams cut to their first 120 samples.
"""

import json
from datetime import date
from pathlib import Path

import httpx2

from running.adapters.intervals.activities import IntervalsActivities
from running.adapters.intervals.client import IntervalsClient
from running.domain.laps import pair

FIXTURES = Path(__file__).parents[1] / "fixtures/intervals"


def recorded(name: str) -> object:
    return json.loads((FIXTURES / name).read_text())


def handle(request: httpx2.Request) -> httpx2.Response:
    match request.url.path:
        case "/api/v1/athlete/0/activities":
            return httpx2.Response(200, json=recorded("activities.json"))
        case "/api/v1/activity/i000002":
            return httpx2.Response(200, json=recorded("activity_intervals.json"))
        case "/api/v1/activity/i000002/streams.json":
            wanted = request.url.params["types"].split(",")
            streams = [
                s for s in recorded("activity_streams.json") if s["type"] in wanted
            ]
            return httpx2.Response(200, json=streams)
        case "/api/v1/athlete/0/events/1000003":
            return httpx2.Response(200, json=recorded("paired_event.json"))
    return httpx2.Response(404)


activities = IntervalsActivities(
    IntervalsClient("k", transport=httpx2.MockTransport(handle))
)


def test_the_run_reports_gap_temperature_and_load_source() -> None:
    [run] = activities.runs(date(2026, 12, 19), date(2026, 12, 21))

    assert (run.id, run.day, run.paired_event_id) == (
        "i000002",
        date(2026, 12, 20),
        1000003,
    )
    assert (run.gap_model, run.gap_s_per_km) == ("STRAVA_RUN", 325)
    assert (run.average_temp, run.weather_temp) == (None, None)
    assert (run.training_load, run.load_source) == (67, "pace (RUN)")
    assert "heartrate" in run.stream_types


def test_laps_follow_the_blocs_of_the_paired_workout() -> None:
    blocks = activities.planned_blocks(1000003)
    laps = activities.laps("i000002")

    assert blocks is not None
    pairs = pair(blocks, laps)
    assert pairs is not None and len(pairs) == 12
    step, lap = pairs[1]
    assert (step.distance_m, lap.pace_s_per_km, lap.average_hr) == (1000, 275, 168)
    assert lap.gap_s_per_km is not None


def test_gap_stream_is_named_ga_velocity_and_missing_ones_are_left_out() -> None:
    streams = activities.streams(
        "i000002", ("time", "heartrate", "ga_velocity", "watts")
    )

    assert set(streams) == {"time", "heartrate", "ga_velocity"}
