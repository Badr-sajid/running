"""Calibrate the overload detector on the history (story 8.3, FR16, AD-29).

The periods of illness or fatigue are typed here and kept in the app database
(calibration_episode), saved with it, never in the repository (AR30). The replay
uses the app's own objective_signals. On the VPS:

    dc run --rm worker /app/.venv/bin/python tools/calibrate.py add \\
        --from 2026-02-03 --to 2026-02-09 --kind sick
    ... tools/calibrate.py list
    ... tools/calibrate.py remove <id>
    ... tools/calibrate.py run [--gap 1.0]   # detected, missed, false alerts
    ... tools/calibrate.py keep --gap 1.0    # new parameter_set if the criterion holds
    ... tools/calibrate.py observe --off     # story 8.4: proposals, not only notes
"""

import argparse
import sys
from datetime import date
from uuid import UUID

from running.adapters.clock.system import SystemClock
from running.adapters.lake.connection import open_lake
from running.adapters.lake.facts import LakeFacts
from running.adapters.persistence.athletes import SqlAthletes
from running.adapters.persistence.database import create_app_engine
from running.adapters.persistence.store import SqlStore
from running.application import calibration
from running.application.calibration import CalibrationError
from running.bootstrap.settings import database, lake_env
from running.domain.overload import Report


def show(report: Report) -> None:
    print(f"Réglage : {report.gap_spreads} écart(s)-type(s)")
    print(f"Jours évalués : {report.evaluated_days}")
    if report.sleep_days:
        print(f"Durée de sommeil reçue sur {report.sleep_days} jours")
    else:
        print("⚠️ Aucune durée de sommeil reçue : ce signal est ignoré (AR10)")
    for e in report.detected:
        print(f"  ✅ détecté  {e.starts_on} → {e.ends_on} ({e.kind})")
    for e in report.missed:
        print(f"  ❌ manqué   {e.starts_on} → {e.ends_on} ({e.kind})")
    for a in report.false_alerts:
        print(f"  ⚠️ fausse alerte {a.first} → {a.last}")
    dated = len(report.detected) + len(report.missed)
    false = len(report.false_alerts)
    print(f"Détectés {len(report.detected)} sur {dated}, fausses alertes {false}")
    print(
        "Critère atteint"
        if report.met
        else "Critère non atteint : l'observation seule reste active"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add")
    add.add_argument("--from", dest="starts_on", type=date.fromisoformat, required=True)
    add.add_argument("--to", dest="ends_on", type=date.fromisoformat, required=True)
    add.add_argument("--kind", choices=("sick", "fatigue"), required=True)
    sub.add_parser("list")
    remove = sub.add_parser("remove")
    remove.add_argument("id", type=UUID)
    run = sub.add_parser("run")
    run.add_argument("--gap", type=float)
    keep = sub.add_parser("keep")
    keep.add_argument("--gap", type=float, required=True)
    observe = sub.add_parser("observe")
    observe.add_argument("--off", action="store_true")
    args = parser.parse_args(argv)

    clock = SystemClock()
    engine = create_app_engine(database())
    store = SqlStore(engine)
    athlete_id = SqlAthletes(engine).the_only_one(clock.now())
    lake = lake_env().settings()
    facts = LakeFacts(lambda: open_lake(lake, read_only=True))
    try:
        match args.command:
            case "add":
                e = calibration.add_episode(
                    store, clock, athlete_id, args.starts_on, args.ends_on, args.kind
                )
                print(f"✓ {e.id} {e.starts_on} → {e.ends_on} ({e.kind})")
            case "list":
                for e in calibration.episodes(store, athlete_id):
                    print(f"{e.id} {e.starts_on} → {e.ends_on} ({e.kind})")
            case "remove":
                calibration.remove_episode(store, athlete_id, args.id)
                print("✓ supprimée")
            case "run":
                show(calibration.try_setting(store, facts, clock, athlete_id, args.gap))
            case "keep":
                version = calibration.retain(store, facts, clock, athlete_id, args.gap)
                print(f"✓ paramètres version {version}")
            case "observe":
                version = calibration.set_observation(
                    store, clock, athlete_id, observation_only=not args.off
                )
                print(f"✓ paramètres version {version}")
    except CalibrationError as error:
        print(f"✗ {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
