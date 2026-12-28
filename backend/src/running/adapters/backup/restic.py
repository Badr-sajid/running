"""The nightly backup with pg_dump and restic (AR41, NFR2).

One lot per night: the `app` database, the `lake` catalog and the Parquet files.
restic encrypts on the server before sending; the repository and its password come
from the environment (RESTIC_REPOSITORY, RESTIC_PASSWORD or RESTIC_PASSWORD_FILE, and
the storage provider's own variables), never from the repository. The password is
also kept off the server and off the storage provider (story 4.14).

The worker runs it under the lake lock: no sync nor maintenance writes meanwhile, so
the catalog and the files agree.
"""

import logging
import os
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from running.application.ports.backup import ChoreFailed

log = logging.getLogger(__name__)

# Fixed, so that a restore finds the dumps at the same path in every snapshot.
STAGING = Path("/tmp/running-backup")
APP_DUMP = "app.dump"
LAKE_DUMP = "lake.dump"
TAG = "nightly"

Runner = Callable[[Sequence[str], Mapping[str, str]], subprocess.CompletedProcess]


def run_command(
    command: Sequence[str], env: Mapping[str, str]
) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(command), env=dict(env), capture_output=True, text=True, check=False
    )


@dataclass(frozen=True)
class Database:
    host: str
    port: int
    name: str
    user: str
    password: str

    def dump(self, file: Path) -> list[str]:
        return [
            "pg_dump",
            "--format=custom",
            f"--file={file}",
            f"--host={self.host}",
            f"--port={self.port}",
            f"--username={self.user}",
            f"--dbname={self.name}",
        ]

    def restore(self, file: Path) -> list[str]:
        return [
            "pg_restore",
            "--exit-on-error",
            "--no-owner",
            f"--host={self.host}",
            f"--port={self.port}",
            f"--username={self.user}",
            f"--dbname={self.name}",
            str(file),
        ]


def configured(env: Mapping[str, str]) -> bool:
    return bool(env.get("RESTIC_REPOSITORY")) and bool(
        env.get("RESTIC_PASSWORD") or env.get("RESTIC_PASSWORD_FILE")
    )


def step(
    run: Runner,
    code: str,
    command: Sequence[str],
    env: Mapping[str, str],
) -> subprocess.CompletedProcess:
    result = run(command, env)
    if result.returncode != 0:
        # The tool's message names no secret; it stays in the log, the code on screen.
        tail = (result.stderr or "").strip()[-300:]
        log.warning("%s: %s exited %s: %s", code, command[0], result.returncode, tail)
        raise ChoreFailed(code)
    return result


class ResticBackup:
    def __init__(
        self,
        app: Database,
        lake: Database,
        data_path: str,
        keep_days: int,
        env: Mapping[str, str] | None = None,
        run: Runner = run_command,
        staging: Path = STAGING,
    ) -> None:
        self._app = app
        self._lake = lake
        self._data_path = data_path
        self._keep_days = keep_days
        self._env = os.environ if env is None else env
        self._run = run
        self._staging = staging

    def run(self) -> None:
        if not configured(self._env):
            raise ChoreFailed("NOT_CONFIGURED")
        shutil.rmtree(self._staging, ignore_errors=True)
        self._staging.mkdir(parents=True)
        try:
            for db, file in ((self._app, APP_DUMP), (self._lake, LAKE_DUMP)):
                env = {**self._env, "PGPASSWORD": db.password}
                step(self._run, "DUMP_FAILED", db.dump(self._staging / file), env)
            step(
                self._run,
                "UPLOAD_FAILED",
                [
                    "restic",
                    "backup",
                    "--host=running",
                    f"--tag={TAG}",
                    str(self._staging),
                    self._data_path,
                ],
                self._env,
            )
            step(
                self._run,
                "PRUNE_FAILED",
                [
                    "restic",
                    "forget",
                    f"--tag={TAG}",
                    f"--keep-within={self._keep_days}d",
                    "--prune",
                ],
                self._env,
            )
        finally:
            shutil.rmtree(self._staging, ignore_errors=True)
