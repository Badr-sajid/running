"""dbt in the worker's process (ADR 0004), one build at a time (AD-6)."""

from collections.abc import Sequence


class DbtFailed(RuntimeError):
    pass


class DbtTransformer:
    def __init__(self, project_dir: str, target: str | None = None) -> None:
        # Imported here: dbt takes a few seconds to import, only the worker needs it.
        from dbt.cli.main import dbtRunner  # noqa: PLC0415

        self._dbt = dbtRunner()
        self._project_dir = project_dir
        self._target = ["--target", target] if target else []

    def build(self, sources: Sequence[str]) -> None:
        """Build and test what depends on these bronze tables, and nothing else."""
        selection = [f"source:bronze.{name}+" for name in sources]
        result = self._dbt.invoke(
            [
                "--quiet",
                "build",
                "--project-dir",
                self._project_dir,
                "--profiles-dir",
                self._project_dir,
                *self._target,
                "--select",
                *selection,
            ]
        )
        if not result.success:
            raise DbtFailed(str(result.exception or "dbt build failed, see the log"))
