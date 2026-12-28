"""A synthetic history for a test account without Courses (AR74, story 3.7).

Writes 16 weeks of plausible Courses, dated from today, into the local lake by the same
path as the real ones (bronze, then dbt), so a Plan can be generated on the Mac. No
14-day stop: the last Course is at most 3 days old. Ids start with "synthetic-" and
come from the day: run it again and the same Courses are replaced, never doubled.
Nothing is written to intervals.icu: this tool has no client.

In the worker container, on the Mac only:

    docker compose -f deploy/compose.yaml -f deploy/compose.dev.yaml run --rm worker \
        /app/.venv/bin/python tools/load_synthetic_history.py --yes-synthetic
    ... --remove   # marks them deleted, as a Course removed from intervals.icu
"""

import argparse
import sys
from datetime import date, datetime, timedelta
from typing import Any

from running.adapters.clock.system import SystemClock
from running.adapters.lake.bronze import LakeBronze
from running.adapters.lake.connection import open_lake
from running.adapters.lake.dbt import DbtTransformer
from running.application.history_import import SOURCES
from running.bootstrap.settings import lake_env

PREFIX = "synthetic-"
WEEKS = 16
# Tuesday, Thursday, Saturday, Sunday: (weekday, km, seconds per km, average HR).
WEEK = ((1, 8, 340, 142), (3, 9, 300, 158), (5, 7, 345, 140), (6, 13, 350, 145))


def activities(today: date, weeks: int = WEEKS) -> list[dict[str, Any]]:
    monday = today - timedelta(days=today.weekday())
    out = []
    for w in range(weeks, -1, -1):
        week_start = monday - timedelta(weeks=w)
        light = w % 4 == 0 and w > 0  # one lighter week in four
        for weekday, km, s_per_km, hr in WEEK:
            day = week_start + timedelta(days=weekday)
            if day >= today:
                continue
            metres = round(km * (0.7 if light else 1) * 1000)
            out.append(
                {
                    "id": f"{PREFIX}{day.isoformat()}",
                    "type": "Run",
                    "start_date_local": datetime.combine(day, datetime.min.time())
                    .replace(hour=7)
                    .isoformat(),
                    "distance": metres,
                    "moving_time": metres * s_per_km // 1000,
                    "average_heartrate": hr,
                }
            )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--yes-synthetic", action="store_true", required=True)
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    env = lake_env()
    now = SystemClock().now()
    runs = activities(now.date())
    bronze = LakeBronze(open_lake(env.settings(), data_path=env.lake_data_path))
    if args.remove:
        bronze.append(now, absent_activity_ids=[a["id"] for a in runs])
    else:
        bronze.append(now, activities=runs)
    DbtTransformer(env.dbt_project_dir).build(SOURCES)
    action = "marquées supprimées" if args.remove else "chargées"
    first, last = runs[0]["start_date_local"][:10], runs[-1]["start_date_local"][:10]
    print(f"{len(runs)} Courses synthétiques {action}, du {first} au {last}.")
    print("Rien n'est écrit dans intervals.icu.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
