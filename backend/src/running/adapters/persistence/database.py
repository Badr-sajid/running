from pydantic import SecretStr
from pydantic_settings import BaseSettings
from sqlalchemy import URL, Engine, create_engine


class DatabaseSettings(BaseSettings):
    """The app database, read from DATABASE_* variables (never from the repository)."""

    database_host: str
    database_name: str
    database_user: str
    database_password: SecretStr
    database_port: int = 5432


def create_app_engine(settings: DatabaseSettings) -> Engine:
    url = URL.create(
        drivername="postgresql+psycopg",
        username=settings.database_user,
        password=settings.database_password.get_secret_value(),
        host=settings.database_host,
        port=settings.database_port,
        database=settings.database_name,
    )
    return create_engine(url, pool_pre_ping=True)
