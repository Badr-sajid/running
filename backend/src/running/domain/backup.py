"""The nightly backup and the weekly lake maintenance (AR41, AR57, FR10)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum


class Chore(StrEnum):
    BACKUP = "backup"
    MAINTENANCE = "maintenance"


@dataclass(frozen=True)
class ChoreRun:
    chore: Chore
    started_at: datetime
    finished_at: datetime
    ok: bool
    cause: str | None  # a code, never a message from a tool (AD-25)

    def __post_init__(self) -> None:
        if self.ok != (self.cause is None):
            raise ValueError("a failed run has a cause, a successful one none")


class BackupState(StrEnum):
    NONE = "none"  # never ran
    OK = "ok"
    FAILED = "failed"


STALE = "STALE"  # the last success is too old: the nightly run did not happen


@dataclass(frozen=True)
class BackupView:
    state: BackupState
    last_success_at: datetime | None
    cause: str | None


def backup_view(
    last: ChoreRun | None,
    last_success_at: datetime | None,
    now: datetime,
    max_age: timedelta,
) -> BackupView:
    """The backup part of the Synchro screen: ⚠️ with the cause, or ✅ (FR10)."""
    if last is None:
        return BackupView(BackupState.NONE, None, None)
    if not last.ok:
        return BackupView(BackupState.FAILED, last_success_at, last.cause)
    if last_success_at is None or now - last_success_at > max_age:
        return BackupView(BackupState.FAILED, last_success_at, STALE)
    return BackupView(BackupState.OK, last_success_at, None)
