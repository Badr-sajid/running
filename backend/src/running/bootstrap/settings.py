"""Settings shared by the composition roots, all from the environment."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import Engine

from running.adapters.lake.connection import LakeSettings
from running.adapters.persistence.database import DatabaseSettings


class LakeEnv(BaseSettings):
    database_host: str
    lake_db_password: SecretStr
    lake_data_path: str = "/data/lake/"
    dbt_project_dir: str = "/app/dbt"

    def settings(self) -> LakeSettings:
        return LakeSettings(
            host=self.database_host,
            user="lake_rw",
            password=self.lake_db_password.get_secret_value(),
        )


class PublicationEnv(BaseSettings):
    # False by default: true on the Mac with the test account, false on the VPS until
    # the launch (AD-5, AD-19).
    publication_enabled: bool = False


def publication() -> PublicationEnv:
    return PublicationEnv()


def database() -> DatabaseSettings:
    return DatabaseSettings()  # type: ignore[call-arg]


def lake_env() -> LakeEnv:
    return LakeEnv()  # type: ignore[call-arg]


def conninfo(engine: Engine) -> str:
    """The libpq string Procrastinate needs, from the app engine's URL."""
    url = engine.url
    return (
        f"host={url.host} port={url.port or 5432} dbname={url.database}"
        f" user={url.username} password={url.password}"
    )
