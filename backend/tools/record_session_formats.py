"""Record how intervals.icu reads one Séance of each type (story 3.1, ADR 0003).

Builds a Séance per type with a synthetic threshold and synthetic HR zones, publishes
it on the TEST account, reads back the workout_doc intervals.icu parsed, then deletes
it. The result goes to tests/fixtures/intervals/session_formats.json, which the
contract test replays. Refuses any account but the one named by --athlete.

    set -a; . ./.env; set +a; uv run python tools/record_session_formats.py --athlete i…
"""

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path
from uuid import UUID

from running.adapters.intervals.calendar import ALL_WORKOUTS, IntervalsCalendar
from running.adapters.intervals.workout_format import to_description
from running.domain.hr_zones import to_five
from running.domain.intensity import IntensityRef, goal_pace
from running.domain.parameters import Parameters
from running.domain.session import (
    SessionType,
    Settings,
    Volume,
    VolumeUnit,
    build,
    to_published,
)
from running.domain.workout import Workout

FIXTURE = Path(__file__).parents[1] / "tests/fixtures/intervals/session_formats.json"
DAY = date(2027, 9, 1)  # far from any real training day
P = Parameters()
SETTINGS = Settings(
    threshold_s_per_km=265,
    parameters=P,
    hr_zones=to_five((130, 145, 158, 170, 185)),
    goal=goal_pace(12540, 42195, P),
)
SESSIONS = [
    (SessionType.EASY, Volume(8000, VolumeUnit.METRES), IntensityRef.Z2),
    (SessionType.LONG, Volume(5400, VolumeUnit.SECONDS), IntensityRef.E),
    (SessionType.RECOVERY, Volume(2400, VolumeUnit.SECONDS), IntensityRef.Z1),
    (SessionType.TEMPO, Volume(6000, VolumeUnit.METRES), IntensityRef.M),
    (SessionType.THRESHOLD, Volume(1200, VolumeUnit.SECONDS), IntensityRef.T),
    (SessionType.INTERVAL, Volume(5000, VolumeUnit.METRES), IntensityRef.I),
    (SessionType.INTERVAL, Volume(450, VolumeUnit.SECONDS), IntensityRef.R),
    (SessionType.RACE_PACE, Volume(8000, VolumeUnit.METRES), IntensityRef.GOAL),
    (SessionType.RACE, Volume(42195, VolumeUnit.METRES), IntensityRef.GOAL),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--athlete", required=True, help="test account id, i…")
    args = parser.parse_args()
    with IntervalsCalendar(os.environ["INTERVALS_API_KEY"]) as calendar:
        client = calendar._client  # noqa: SLF001  trial tool, same client
        account = client.request("GET", client.athlete("")).json()["id"]
        if account != args.athlete:
            print(f"Refus : la clé ouvre {account}, pas {args.athlete}.")
            return 1
        records = []
        for n, (kind, volume, ref) in enumerate(SESSIONS):
            blocks = to_published(build(kind, volume, ref, SETTINGS))
            workout = Workout(
                id=UUID(int=0x3_1000 + n), day=DAY, name=f"Essai {kind}", blocks=blocks
            )
            calendar.upsert(workout)
            events = client.request(
                "GET", client.athlete("/events"), params=ALL_WORKOUTS
            ).json()
            (event,) = [e for e in events if e.get("external_id") == str(workout.id)]
            calendar.delete(workout.id)
            records.append(
                {
                    "type": kind,
                    "volume": [volume.amount, volume.unit],
                    "ref": ref,
                    "description": to_description(blocks),
                    "workout_doc": {"steps": event["workout_doc"]["steps"]},
                }
            )
            print(f"  {kind} ({ref}) : relu et supprimé")
    FIXTURE.write_text(json.dumps(records, indent=1, ensure_ascii=False) + "\n")
    print(f"→ {FIXTURE.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
