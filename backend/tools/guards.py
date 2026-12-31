"""Turn the protections that read the history on or off together.

They are the two history guards (hausse d'une sortie, hausse du volume), Mode
Reprise and the refusal after a stop of 14 days. Off for a first Plan built on the
coureur's choices alone, or for an account without recent runs; on again for the
Plans after it. The other guards (days, long run day, unavailabilities, sessions,
race day, light weeks, intensity, taper) always stay. On the VPS:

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
        print("Mode Reprise et arrêt :", "actifs" if p.comeback_rules else "éteints")
        return 0
    version = set_history_guards(store, clock, athlete_id, on=args.setting == "on")
    state = "actifs" if args.setting == "on" else "éteints"
    print(
        f"✓ garde-fous d'historique, Mode Reprise et arrêt {state} "
        f"(paramètres version {version})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
