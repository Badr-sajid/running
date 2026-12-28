"""Weekly DuckLake maintenance (AR41), under the lake lock like every lake writer.

Merges the small files the nightly syncs leave, expires old snapshots (the app never
travels back in time: the backups keep 30 days), then deletes the files nothing
points to any more.
"""

import logging
from collections.abc import Callable

import duckdb

from running.application.ports.backup import ChoreFailed

log = logging.getLogger(__name__)


class DuckLakeMaintenance:
    def __init__(
        self, open_writer: Callable[[], duckdb.DuckDBPyConnection], keep_days: int
    ) -> None:
        self._open = open_writer
        self._keep_days = int(keep_days)

    def maintain(self) -> None:
        older = f"now() - INTERVAL '{self._keep_days} days'"
        try:
            connection = self._open()
            try:
                for call in (
                    "CALL ducklake_merge_adjacent_files('lake')",
                    f"CALL ducklake_expire_snapshots('lake', older_than => {older})",
                    f"CALL ducklake_cleanup_old_files('lake', older_than => {older})",
                    "CALL ducklake_delete_orphaned_files('lake',"
                    f" older_than => {older})",
                ):
                    connection.execute(call)
            finally:
                connection.close()
        except duckdb.Error as error:
            log.warning("lake maintenance failed: %s", type(error).__name__)
            raise ChoreFailed("MAINTENANCE_FAILED") from error
