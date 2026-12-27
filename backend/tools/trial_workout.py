"""Trial tool of epic 1: publish, edit, move and delete THE test workout (AD-5, AD-19).

It calls the adapter directly, which only this tool may do; the outbox replaces it in
epic 3. It writes nothing but the one test workout, and only to the account named by
--athlete: the test account from the Mac (story 1.3), the real account from the
version deployed on the VPS (story 1.5, AD-19). From backend/, key in .env:

    uv run python tools/trial_workout.py account
    uv run python tools/trial_workout.py scenario --athlete i123456 --day 2027-01-05
    uv run python tools/trial_workout.py publish --athlete i123456 --day 2027-01-05
    uv run python tools/trial_workout.py show
    uv run python tools/trial_workout.py fit
    uv run python tools/trial_workout.py delete --athlete i123456
"""

import argparse
import sys
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from running.adapters.intervals.account import IntervalsAccount
from running.adapters.intervals.calendar import IntervalsCalendar
from running.adapters.intervals.client import IntervalsClient
from running.adapters.intervals.fit import planned_steps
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


def show_account(account: IntervalsAccount) -> None:
    settings = account.run_settings()
    pace = settings.threshold_pace_s_per_km
    print(f"Compte : {account.athlete_id()}")
    print(f"  zones FC (course) : {len(settings.hr_zones)}, bornes {settings.hr_zones}")
    print(
        f"  seuil d'allure : {f'{pace // 60}:{pace % 60:02d}/km' if pace else 'vide'}"
    )
    print(f"  modèle GAP : {settings.gap_model}")


def show_fit(calendar: IntervalsCalendar) -> None:
    content = calendar.planned_fit(TRIAL_ID)
    if content is None:
        print("Aucune Séance de test publiée.")
        return
    print("Ce que la montre recevra :")
    for step in planned_steps(content):
        print(f"  {step.intensity or '':9} {step.duration:>8}  {step.target}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("scenario", "publish", "delete"):
        command = commands.add_parser(name)
        # Writes only go to the account the user names: a wrong key is refused.
        command.add_argument("--athlete", required=True, help="e.g. i123456")
    for name in ("scenario", "publish"):
        commands.choices[name].add_argument(
            "--day", type=date.fromisoformat, required=True
        )
    commands.choices["publish"].add_argument("--edited", action="store_true")
    for name in ("show", "fit", "account"):
        commands.add_parser(name)
    args = parser.parse_args()

    settings = Settings()  # type: ignore[call-arg]  # values come from the environment
    client = IntervalsClient(
        settings.intervals_api_key.get_secret_value(), settings.intervals_athlete_id
    )
    try:
        calendar = IntervalsCalendar.on(client)
        account = IntervalsAccount(client)
        if getattr(args, "athlete", None) and account.athlete_id() != args.athlete:
            print(
                f"Refusé : la clé appartient au compte {account.athlete_id()},"
                f" pas à {args.athlete}."
            )
            return 2
        trial = Trial(calendar)
        match args.command:
            case "scenario":
                scenario(trial, args.day)
            case "publish":
                trial.publish(trial_workout(args.day, args.edited))
            case "delete":
                trial.delete()
            case "show":
                print(calendar.get(TRIAL_ID) or "Aucune Séance de test publiée.")
            case "fit":
                show_fit(calendar)
            case "account":
                show_account(account)
    finally:
        client.close()
    return 1 if trial.failures else 0


if __name__ == "__main__":
    sys.exit(main())
