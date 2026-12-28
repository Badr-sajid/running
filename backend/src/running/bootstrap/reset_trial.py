"""Erase the trial state on the server (AR73), before deploying story 4.2.

    dc exec worker /app/.venv/bin/python -m running.bootstrap.reset_trial --yes-trial

Keeps the imported history, the lake and the AI costs. Refused while
PUBLICATION_ENABLED is true."""

import argparse
import sys

from running.adapters.clock.system import SystemClock
from running.adapters.lake.connection import open_lake
from running.adapters.lake.facts import LakeFacts
from running.adapters.persistence.athletes import SqlAthletes
from running.adapters.persistence.database import create_app_engine
from running.adapters.persistence.store import SqlStore
from running.application.trial_reset import TrialResetRefused, reset_trial_state
from running.bootstrap.settings import database, lake_env, publication


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--yes-trial", action="store_true", required=True)
    parser.parse_args()
    clock = SystemClock()
    engine = create_app_engine(database())
    athlete_id = SqlAthletes(engine).the_only_one(clock.now())
    lake = lake_env().settings()
    facts = LakeFacts(lambda: open_lake(lake, read_only=True))
    try:
        reset_trial_state(
            SqlStore(engine),
            facts,
            clock,
            athlete_id,
            publication().publication_enabled,
        )
    except TrialResetRefused as refused:
        print(f"✗ {refused}", file=sys.stderr)
        return 1
    print("✓ état d'essai effacé : Profil à valider de nouveau, seuil réestimé")
    return 0


if __name__ == "__main__":
    sys.exit(main())
