"""The initial import, cut in batches of days, newest first (AD-2, FR-1)."""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum


class BatchStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


@dataclass(frozen=True)
class Batch:
    seq: int  # 0 is the newest
    oldest: date
    newest: date
    status: BatchStatus = BatchStatus.PENDING
    error_code: str | None = None


def plan_batches(first_day: date, today: date, days: int) -> list[Batch]:
    """Batches of `days` days from today back to the first activity, newest first."""
    if days < 1:
        raise ValueError("a batch covers at least one day")
    batches: list[Batch] = []
    newest = today
    while newest >= first_day:
        oldest = max(first_day, newest - timedelta(days=days - 1))
        batches.append(Batch(len(batches), oldest, newest))
        newest = oldest - timedelta(days=1)
    return batches


def months_back(day: date, months: int) -> date:
    month = day.month - months
    year = day.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    for last in (31, 30, 29, 28):
        try:
            return date(year, month, min(day.day, last))
        except ValueError:
            continue
    raise AssertionError("unreachable")


def history_ready(batches: list[Batch], today: date, months: int) -> bool:
    """True once every batch touching the last `months` months is done.

    With a shorter history, that is every batch: the whole history is there.
    """
    since = months_back(today, months)
    recent = [b for b in batches if b.newest >= since]
    return all(b.status is BatchStatus.DONE for b in recent)


def first_unfinished(batches: list[Batch]) -> Batch | None:
    """The batch to run next: the newest one not done yet."""
    return next(
        (
            b
            for b in sorted(batches, key=lambda b: b.seq)
            if b.status != BatchStatus.DONE
        ),
        None,
    )


@dataclass(frozen=True)
class HistoryImport:
    id: object
    started_at: object  # datetime, UTC
    first_activity_on: date | None
    parameter_set_id: object
    batches: tuple[Batch, ...]
