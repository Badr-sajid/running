"""Open the lake: a DuckLake catalog in Postgres (database `lake`) and Parquet (AD-2).

DuckLake records its data path in the catalog on first use. A writer must always give
that same absolute path; a reader gives none and uses the recorded one.
"""

from dataclasses import dataclass

import duckdb


@dataclass(frozen=True)
class LakeSettings:
    host: str
    user: str
    password: str
    port: int = 5432
    database: str = "lake"


def open_lake(
    settings: LakeSettings, *, data_path: str | None = None, read_only: bool = False
) -> duckdb.DuckDBPyConnection:
    """A DuckDB connection with the lake attached as `lake`.

    Pass `data_path` to write; leave it out to read with the path the catalog recorded.
    """
    if read_only and data_path is not None:
        raise ValueError("a reader uses the data path recorded in the catalog")
    catalog = "ducklake:postgres:" + _conninfo(
        dbname=settings.database,
        host=settings.host,
        port=str(settings.port),
        user=settings.user,
        password=settings.password,
    )
    options = []
    if data_path is not None:
        options.append(f"DATA_PATH {_literal(data_path)}")
    if read_only:
        options.append("READ_ONLY")
    connection = duckdb.connect()
    connection.execute("LOAD ducklake")
    connection.execute(
        f"ATTACH {_literal(catalog)} AS lake"
        + (f" ({', '.join(options)})" if options else "")
    )
    return connection


def _conninfo(**values: str) -> str:
    """A libpq connection string; quoting keeps any password character intact."""
    quoted = (
        value.replace("\\", "\\\\").replace("'", "\\'") for value in values.values()
    )
    return " ".join(
        f"{key}='{value}'" for key, value in zip(values, quoted, strict=True)
    )


def _literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"
