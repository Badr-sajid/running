"""Turn the two history guards on or off (hausse d'une sortie, hausse du volume).

For an account without recent runs only: these guards compare every Séance with the
last 30 days and the last normal week, so with no history no Plan can pass. The
other guards (days, long run day, unavailabilities, sessions, race day, light weeks,
intensity, taper) always stay. On the VPS:

    dc run --rm worker /app/.venv/bin/python tools/guards.py off
    dc run --rm worker /app/.venv/bin/python tools/guards.py on
    dc run --rm worker /app/.venv/bin/python tools/guards.py status

A Plan already generated keeps the setting it was made with.
"""

import argparse
import sys

from running.adapters.clock.system import SystemClock
from running.adapters.persistence.athletes import SqlAthletes
from running.adapters.persistence.database import create_app_engine
from running.adapters.persistence.store import SqlStore
from running.application.parameters import current_parameters, set_history_guards
from running.bootstrap.settings import database


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("setting", choices=("on", "off", "status"))
    args = parser.parse_args(argv)
    clock = SystemClock()
    engine = create_app_engine(database())
    store = SqlStore(engine)
    athlete_id = SqlAthletes(engine).the_only_one(clock.now())
    if args.setting == "status":
        with store.transaction() as tx:
            _, p = current_parameters(tx, athlete_id, clock.now())
        print("garde-fous d'historique :", "actifs" if p.history_guards else "éteints")
        return 0
    version = set_history_guards(store, clock, athlete_id, on=args.setting == "on")
    state = "actifs" if args.setting == "on" else "éteints"
    print(f"✓ garde-fous d'historique {state} (paramètres version {version})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
