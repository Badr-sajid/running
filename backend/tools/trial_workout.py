"""Trial tool of epic 1: publish, edit, move and delete THE test workout (AD-5, AD-19).

Only for the intervals.icu test account. It calls the adapter directly, which only this
tool may do; the outbox replaces it in epic 3. From backend/, with the key in .env:

    uv run python tools/trial_workout.py scenario --day 2027-01-05
    uv run python tools/trial_workout.py publish --day 2027-01-05 [--edited]
    uv run python tools/trial_workout.py show
    uv run python tools/trial_workout.py delete
"""

import argparse
import sys
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from running.adapters.intervals.calendar import IntervalsCalendar
from running.domain.workout import (
    HrZones,
    PaceRange,
    Repeat,
    Step,
    StepKind,
    Workout,
)

# The one and only test workout: its id is its external_id in intervals.icu.
TRIAL_ID = UUID("0194f3a1-7c00-7000-8000-00000000c0de")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    intervals_api_key: SecretStr
    intervals_athlete_id: str = "0"


def trial_workout(day: date, edited: bool = False) -> Workout:
    """Warm-up by heart rate, repeats at an absolute pace, cool-down by heart rate."""
    return Workout(
        id=TRIAL_ID,
        day=day,
        name="Séance de test (modifiée)" if edited else "Séance de test",
        blocks=(
            Step(kind=StepKind.WARMUP, target=HrZones(2, 2), duration_s=900),
            Repeat(
                count=6 if edited else 5,
                steps=(
                    Step(
                        kind=StepKind.ACTIVE,
                        target=PaceRange(270, 280),
                        distance_m=1000,
                    ),
                    Step(kind=StepKind.RECOVERY, target=HrZones(1, 1), duration_s=120),
                ),
            ),
            Step(kind=StepKind.COOLDOWN, target=HrZones(1, 1), duration_s=600),
        ),
    )


class Trial:
    def __init__(self, calendar: IntervalsCalendar) -> None:
        self.calendar = calendar
        self.failures = 0

    def check(self, ok: bool, label: str) -> None:
        print(f"  {'✅' if ok else '❌'} {label}")
        self.failures += not ok

    def publish(self, workout: Workout) -> None:
        self.calendar.upsert(workout)
        # get() raises if two events share the external_id: reaching the check
        # proves there is a single one.
        read_back = self.calendar.get(TRIAL_ID)
        self.check(read_back is not None, "un seul événement, retrouvé par external_id")
        self.check(
            read_back == workout, "relu à l'identique : date, nom, Blocs, cibles"
        )
        if read_back is not None and read_back != workout:
            print(f"     attendu : {workout}\n     relu    : {read_back}")

    def delete(self) -> None:
        self.calendar.delete(TRIAL_ID)
        self.check(self.calendar.get(TRIAL_ID) is None, "Séance supprimée")

    def others(self) -> set[tuple[Any, ...]]:
        """Fingerprint of every event that is not the test workout."""
        return {
            (e["id"], e.get("updated"), e.get("start_date_local"), e.get("name"))
            for e in self.calendar.all_events()
            if e.get("external_id") != str(TRIAL_ID)
        }


def scenario(trial: Trial, day: date) -> None:
    before = trial.others()
    print(f"Autres événements du calendrier : {len(before)}")
    print(f"1. Publication le {day}")
    trial.publish(trial_workout(day))
    print("2. Republication identique")
    trial.publish(trial_workout(day))
    print("3. Modification : 6 répétitions au lieu de 5, nouveau nom")
    trial.publish(trial_workout(day, edited=True))
    moved = day + timedelta(days=2)
    print(f"4. Déplacement au {moved}")
    trial.publish(trial_workout(moved, edited=True))
    print("5. Suppression")
    trial.delete()
    trial.check(trial.others() == before, "aucun autre événement touché")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("scenario", "publish"):
        command = commands.add_parser(name)
        command.add_argument("--day", type=date.fromisoformat, required=True)
    commands.choices["publish"].add_argument("--edited", action="store_true")
    commands.add_parser("show")
    commands.add_parser("delete")
    args = parser.parse_args()

    settings = Settings()  # type: ignore[call-arg]  # values come from the environment
    with IntervalsCalendar(
        settings.intervals_api_key.get_secret_value(), settings.intervals_athlete_id
    ) as calendar:
        trial = Trial(calendar)
        match args.command:
            case "scenario":
                scenario(trial, args.day)
            case "publish":
                trial.publish(trial_workout(args.day, args.edited))
            case "show":
                print(calendar.get(TRIAL_ID) or "Aucune Séance de test publiée.")
            case "delete":
                trial.delete()
    return 1 if trial.failures else 0


if __name__ == "__main__":
    sys.exit(main())
