"""Trial tool of epic 1 (story 1.6): read a run back, and take stock of the account.

It only reads: nothing is written to intervals.icu, nothing is kept on disk. From
backend/, key in .env, or on the VPS through the intervals-trial service:

    uv run python tools/inspect_run.py run --day 2027-01-05
    uv run python tools/inspect_run.py run --activity i123456789
    uv run python tools/inspect_run.py inventory --since 2025-01-01
"""

import argparse
import statistics
import sys
from datetime import date, timedelta

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from running.adapters.clock.system import SystemClock
from running.adapters.intervals.account import IntervalsAccount
from running.adapters.intervals.activities import IntervalsActivities, RunActivity
from running.adapters.intervals.client import IntervalsClient
from running.domain.laps import Lap, fits, flatten, pair
from running.domain.workout import HrZones, PaceRange, Step

STREAMS = ("time", "heartrate", "altitude", "fixed_altitude", "ga_velocity")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    intervals_api_key: SecretStr
    intervals_athlete_id: str = "0"


def pace(s_per_km: int | None) -> str:
    return f"{s_per_km // 60}:{s_per_km % 60:02d}/km" if s_per_km else "—"


def planned(step: Step) -> str:
    amount = f"{step.duration_s} s" if step.duration_s else f"{step.distance_m} m"
    match step.target:
        case PaceRange(low, high):
            target = f"{pace(low)}-{pace(high)}"
        case HrZones(first, last):
            target = f"Z{first}" if first == last else f"Z{first}-Z{last}"
    return f"{step.kind:9} {amount:>7} {target:17}"


def done(lap: Lap) -> str:
    hr = f"{lap.average_hr} bpm" if lap.average_hr else "—"
    return (
        f"{lap.moving_time_s:>5} s {lap.distance_m:>7.0f} m  {pace(lap.pace_s_per_km)}"
        f"  GAP {pace(lap.gap_s_per_km)}  FC {hr}"
    )


def show_laps(activities: IntervalsActivities, run: RunActivity) -> list[str]:
    """Each lap against its Bloc; returns the fallbacks to choose."""
    laps = activities.laps(run.id)
    blocks = (
        activities.planned_blocks(run.paired_event_id) if run.paired_event_id else None
    )
    if blocks is None:
        print("  Pas de Séance associée lisible : laps seuls.")
        for lap in laps:
            print(f"    {done(lap)}")
        return ["aucune Séance associée à la Course"]
    steps = flatten(blocks)
    print(f"  {len(laps)} laps pour {len(steps)} Blocs prévus :")
    for i in range(max(len(steps), len(laps))):
        step = steps[i] if i < len(steps) else None
        lap = laps[i] if i < len(laps) else None
        mark = "✅" if step and lap and fits(step, lap) else "❌"
        left = planned(step) if step else "—"
        print(f"    {mark} {left:37} | {done(lap) if lap else '—'}")
    return [] if pair(blocks, laps) else ["laps décalés par rapport aux Blocs"]


def report(
    activities: IntervalsActivities, account: IntervalsAccount, run: RunActivity
) -> list[str]:
    fallbacks = []
    streams = activities.streams(run.id, STREAMS)
    times = streams.get("time", [])
    steps = [b - a for a, b in zip(times, times[1:], strict=False)]
    zones = account.run_settings().hr_zones
    print("Rapport (OQ-4, OQ-5, AR7, AR8) :")
    if "heartrate" in streams and steps:
        print(f"  FC : un point toutes les {statistics.median(steps)} s (médiane)")
    else:
        print("  FC : ❌ pas de stream")
        fallbacks.append("pas de FC")
    print(
        f"  altitude : {'✅' if 'altitude' in streams else '❌'} enregistrée,"
        f" {'✅' if 'fixed_altitude' in streams else '❌'} corrigée"
    )
    print(
        f"  stream GAP (ga_velocity) : {'✅' if 'ga_velocity' in streams else '❌'},"
        f" GAP moyen {pace(run.gap_s_per_km)}, modèle {run.gap_model}"
    )
    if "ga_velocity" not in streams or run.gap_model in (None, "NONE"):
        fallbacks.append("pas de GAP")
    device, weather = run.average_temp, run.weather_temp
    print(f"  température : appareil {device or '—'}, météo {weather or '—'}")
    print(f"  charge : {run.training_load}, source {run.load_source}")
    print(f"  zones FC du compte : {len(zones)}")
    if len(zones) < 5:
        fallbacks.append(f"{len(zones)} zones de FC seulement")
    return fallbacks


def find_run(activities: IntervalsActivities, args: argparse.Namespace) -> RunActivity:
    day = args.day or SystemClock().now().date()
    runs = activities.runs(day - timedelta(days=0 if args.day else 7), day)
    matches = [r for r in runs if r.id == args.activity] if args.activity else runs[-1:]
    if not matches:
        raise SystemExit("Aucune Course trouvée.")
    return matches[0]


def inventory(
    activities: IntervalsActivities, account: IntervalsAccount, since: date
) -> None:
    runs = activities.runs(since, SystemClock().now().date())
    paired = [r for r in runs if r.paired_event_id]
    matching = 0
    for run in paired:
        blocks = activities.planned_blocks(run.paired_event_id)  # type: ignore[arg-type]
        if blocks and pair(blocks, activities.laps(run.id)):
            matching += 1
    print(f"Inventaire depuis le {since} (AR72) :")
    print(f"  zones FC (course) : {len(account.run_settings().hr_zones)}")
    print(f"  Courses : {len(runs)}, dont {len(paired)} associées à une séance prévue")
    print(f"  Courses dont les laps suivent les Blocs : {matching}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("--day", type=date.fromisoformat)
    run.add_argument("--activity")
    stock = commands.add_parser("inventory")
    stock.add_argument("--since", type=date.fromisoformat, required=True)
    args = parser.parse_args()

    settings = Settings()  # type: ignore[call-arg]  # values come from the environment
    client = IntervalsClient(
        settings.intervals_api_key.get_secret_value(), settings.intervals_athlete_id
    )
    try:
        activities, account = IntervalsActivities(client), IntervalsAccount(client)
        if args.command == "inventory":
            inventory(activities, account, args.since)
            return 0
        found = find_run(activities, args)
        print(
            f"Course {found.id} du {found.day} : {found.distance_m / 1000:.2f} km,"
            f" {found.name}"
        )
        fallbacks = show_laps(activities, found) + report(activities, account, found)
    finally:
        client.close()
    for fallback in fallbacks:
        print(f"⚠️  repli à choisir, puis à noter dans l'architecture : {fallback}")
    return 1 if fallbacks else 0


if __name__ == "__main__":
    sys.exit(main())
