"""Read or change the per-run cap (plafond de sortie), in % of the longest run of
the 30 days before (story 3.3, AR11). A new parameter_set version; a Plan already
generated keeps the cap it was made with. On the VPS:

    dc run --rm worker /app/.venv/bin/python tools/run_cap.py status
    dc run --rm worker /app/.venv/bin/python tools/run_cap.py 115
"""

import argparse
import sys

from running.adapters.clock.system import SystemClock
from running.adapters.persistence.athletes import SqlAthletes
from running.adapters.persistence.database import create_app_engine
from running.adapters.persistence.store import SqlStore
from running.application.parameters import current_parameters, set_run_cap
from running.bootstrap.settings import database


def parser() -> argparse.ArgumentParser:
    built = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    # « %% »: argparse formats help strings, a lone % is refused.
    built.add_argument("setting", help="status, or the cap in %% (e.g. 115)")
    return built


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    clock = SystemClock()
    engine = create_app_engine(database())
    store = SqlStore(engine)
    athlete_id = SqlAthletes(engine).the_only_one(clock.now())
    if args.setting == "status":
        with store.transaction() as tx:
            _, p = current_parameters(tx, athlete_id, clock.now())
        print(f"plafond de sortie : {p.run_cap_pct} %")
        return 0
    try:
        version = set_run_cap(store, clock, athlete_id, int(args.setting))
    except ValueError as error:
        print(f"✗ {error}", file=sys.stderr)
        return 2
    print(f"✓ plafond de sortie à {args.setting} % (paramètres version {version})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
