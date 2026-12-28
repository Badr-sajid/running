"""The Feedback (FR14, AD-7, AD-23): three parts, each checked before it is kept.

A point fort, a point à améliorer and a suite. Every number written must be among
the facts given (NFR9), and the point fort carries at least one: no compliment
without a figure."""

import json
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from running.domain.llm_output import RejectedOutput, check_numbers, numbers

FEEDBACK_SCHEMA = {
    "type": "object",
    "properties": {
        "strength": {"type": "string"},
        "improvement": {"type": "string"},
        "consequence": {"type": "string"},
    },
    "required": ["strength", "improvement", "consequence"],
    "additionalProperties": False,
}
MAX_PART_LENGTH = 400


class FeedbackStatus(StrEnum):
    GENERATING = "generating"
    READY = "ready"
    FAILED = "failed"
    STOPPED = "stopped"  # « Arrêter l'analyse »: avis indisponible


class FailureCause(StrEnum):
    REJECTED = "rejected"  # replies rejected or refused: « avis indisponible »
    TECHNICAL = "technical"  # an outage: « erreur d'analyse »


@dataclass(frozen=True)
class FeedbackText:
    strength: str
    improvement: str
    consequence: str


@dataclass(frozen=True)
class Feedback:
    icu_activity_id: str
    status: FeedbackStatus
    text: FeedbackText | None
    failure_cause: FailureCause | None
    relaunch_count: int
    job_id: int | None
    updated_at: datetime
    parameter_set_id: UUID | None = None


def parse_feedback(text: str | None, allowed: set[float]) -> FeedbackText:
    if text is None:
        raise RejectedOutput("REFUSED", "le modèle a refusé de répondre")
    try:
        raw = json.loads(text)
        parts = FeedbackText(
            raw["strength"].strip(),
            raw["improvement"].strip(),
            raw["consequence"].strip(),
        )
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise RejectedOutput("MALFORMED", "réponse illisible") from error
    for part in (parts.strength, parts.improvement, parts.consequence):
        if not part:
            raise RejectedOutput("MALFORMED", "une des trois parties est vide")
        if len(part) > MAX_PART_LENGTH:
            raise RejectedOutput("TOO_LONG", "une partie dépasse trois phrases")
    check_numbers([parts.strength, parts.improvement, parts.consequence], allowed)
    if not numbers(parts.strength):
        raise RejectedOutput(
            "NO_FIGURE", "le point fort doit s'appuyer sur un chiffre des faits"
        )
    return parts
