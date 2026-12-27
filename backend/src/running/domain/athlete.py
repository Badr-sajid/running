"""The athlete: in v1, one person known by first name (NFR6, AD-16)."""

from dataclasses import dataclass
from uuid import UUID

FIRST_NAME_MAX_LENGTH = 40


class InvalidFirstName(ValueError):
    """The first name is refused; `code` is the stable API error code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def clean_first_name(raw: str) -> str:
    """The first name as stored: trimmed, inner runs of spaces made single."""
    name = " ".join(raw.split())
    if not name:
        raise InvalidFirstName("FIRST_NAME_EMPTY")
    if len(name) > FIRST_NAME_MAX_LENGTH:
        raise InvalidFirstName("FIRST_NAME_TOO_LONG")
    return name


@dataclass(frozen=True)
class Athlete:
    id: UUID
    first_name: str | None
