from datetime import date, datetime
from zoneinfo import ZoneInfo


def local_date(instant: datetime, timezone: ZoneInfo) -> date:
    if instant.utcoffset() is None:
        raise ValueError("instant must be timezone-aware")
    return instant.astimezone(timezone).date()
