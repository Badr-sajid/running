from uuid import UUID

from pydantic import SecretStr
from pydantic_settings import BaseSettings


class _Keys(BaseSettings):
    intervals_api_key: SecretStr


class EnvCredentials:
    """v1: one athlete, keys from the environment (AD-16). Read on use, never logged."""

    def intervals_api_key(self, athlete_id: UUID) -> str:
        return _Keys().intervals_api_key.get_secret_value()  # type: ignore[call-arg]
