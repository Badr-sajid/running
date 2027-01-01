from datetime import date, datetime
from zoneinfo import ZoneInfo

from running.application.ports.clock import Clock
from running.application.ports.store import Tx
from running.domain.local_date import local_date

# Before the profile is validated, no time zone is known yet: days are UTC days.
DEFAULT_TIMEZONE = "UTC"


def today(tx: Tx, clock: Clock, athlete_id) -> date:
    """Today in the athlete's time zone (AD-14), through the Clock port only."""
    return local_day(tx, athlete_id, clock.now())


def local_day(tx: Tx, athlete_id, instant: datetime) -> date:
    """The athlete's day of a stored instant: never its UTC day (AD-14)."""
    profile = tx.profile(athlete_id)
    zone = profile.timezone if profile else DEFAULT_TIMEZONE
    return local_date(instant, ZoneInfo(zone))
