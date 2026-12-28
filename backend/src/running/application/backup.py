"""Story 4.14: run the backup and the maintenance, and show the backup's state."""

import logging
from datetime import timedelta

from running.application.ports.backup import Backup, ChoreFailed, LakeMaintenance
from running.application.ports.clock import Clock
from running.application.ports.store import Store
from running.domain.backup import BackupView, Chore, ChoreRun, backup_view
from running.domain.parameters import Parameters

log = logging.getLogger(__name__)


def _record(store: Store, clock: Clock, chore: Chore, step) -> ChoreRun:
    started = clock.now()
    cause = None
    try:
        step()
    except ChoreFailed as failed:
        cause = failed.code
        log.warning("%s failed: %s", chore.value, cause)
    run = ChoreRun(chore, started, clock.now(), cause is None, cause)
    with store.transaction() as tx:
        tx.record_chore(run)
    return run


def run_backup(store: Store, backup: Backup, clock: Clock) -> ChoreRun:
    """Every night, under the lake lock: no sync nor maintenance writes meanwhile."""
    return _record(store, clock, Chore.BACKUP, backup.run)


def run_maintenance(store: Store, lake: LakeMaintenance, clock: Clock) -> ChoreRun:
    """Every week, under the lake lock too."""
    return _record(store, clock, Chore.MAINTENANCE, lake.maintain)


def backup_status(store: Store, clock: Clock, p: Parameters) -> BackupView:
    with store.transaction() as tx:
        last = tx.last_chore(Chore.BACKUP)
        success = tx.last_chore(Chore.BACKUP, ok=True)
    return backup_view(
        last,
        success.finished_at if success else None,
        clock.now(),
        timedelta(hours=p.backup_max_age_h),
    )
