"""The Ressenti (FR12, AD-23): one tap, given before any figure, never changed."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Feeling(StrEnum):
    EASY = "easy"  # 😌 facile
    NORMAL = "normal"  # 😐 normal
    HARD = "hard"  # 🥵 dur


@dataclass(frozen=True)
class GivenFeeling:
    icu_activity_id: str
    value: Feeling
    recorded_at: datetime
