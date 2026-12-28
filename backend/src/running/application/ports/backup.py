"""The nightly backup and the lake maintenance (AR41): both run under the lake lock."""

from typing import Protocol


class ChoreFailed(Exception):
    """A step failed; `code` is shown on the Synchro screen, never the tool's output."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Backup(Protocol):
    def run(self) -> None:
        """Dump the app and lake databases, send them with the lake files, encrypted,
        then forget what is older than the retention. Raises ChoreFailed."""
        ...


class LakeMaintenance(Protocol):
    def maintain(self) -> None:
        """Merge small files, expire old snapshots, delete unused files."""
        ...
