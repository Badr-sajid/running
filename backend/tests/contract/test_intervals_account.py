"""Account reads, against the shapes intervals.icu returned on the test account."""

import httpx2

from running.adapters.intervals.account import IntervalsAccount, RunSettings
from running.adapters.intervals.client import IntervalsClient

# Recorded on 2026-12-26 (test account), trimmed to the fields read; id anonymised.
ATHLETE = {"id": "i000001", "name": "Compte de test"}
RUN_SETTINGS = {
    "types": ["Run", "VirtualRun", "TrailRun"],
    "hr_zones": [119, 149, 160, 184, 194],
    "threshold_pace": 3.7037036,
    "pace_units": "MINS_KM",
    "gap_model": "STRAVA_RUN",
}


def account(run_settings: dict) -> IntervalsAccount:
    def handle(request: httpx2.Request) -> httpx2.Response:
        match request.url.path:
            case "/api/v1/athlete/0":
                return httpx2.Response(200, json=ATHLETE)
            case "/api/v1/athlete/0/sport-settings/Run":
                return httpx2.Response(200, json=run_settings)
        return httpx2.Response(404)

    return IntervalsAccount(
        IntervalsClient("k", transport=httpx2.MockTransport(handle))
    )


def test_athlete_id_is_the_account_own_id() -> None:
    assert account(RUN_SETTINGS).athlete_id() == "i000001"


def test_run_settings_convert_the_threshold_to_seconds_per_km() -> None:
    assert account(RUN_SETTINGS).run_settings() == RunSettings(
        hr_zones=(119, 149, 160, 184, 194),
        threshold_pace_s_per_km=270,
        gap_model="STRAVA_RUN",
    )


def test_an_empty_threshold_reads_as_none() -> None:
    settings = account({**RUN_SETTINGS, "threshold_pace": None}).run_settings()

    assert settings.threshold_pace_s_per_km is None
