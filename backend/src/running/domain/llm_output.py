"""What the LLM may write, and the check that rejects the rest (AD-7, AD-9, AR32).

The LLM proposes a skeleton: per Séance a date, a type, a volume, an intensity
reference and a justification, plus the Plan's story. The domain checks it before
anything is kept. Any number in a text that is absent from the facts it was given
rejects the whole reply, which counts as an attempt.
"""

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from running.domain.intensity import IntensityRef
from running.domain.session import (
    ALLOWED_REFS,
    SessionType,
    Volume,
    VolumeUnit,
)

# Types the LLM may place: the Épreuve is placed by the code alone (AD-9).
LLM_TYPES = tuple(t for t in SessionType if t is not SessionType.RACE)

SKELETON_SCHEMA = {
    "type": "object",
    "properties": {
        "plan_rationale": {"type": "string"},
        "sessions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "date": {"type": "string", "format": "date"},
                    "type": {"type": "string", "enum": [t.value for t in LLM_TYPES]},
                    "volume": {
                        "type": "object",
                        "properties": {
                            "amount": {"type": "integer"},
                            "unit": {"type": "string", "enum": ["m", "s"]},
                        },
                        "required": ["amount", "unit"],
                        "additionalProperties": False,
                    },
                    "intensity_ref": {
                        "type": "string",
                        "enum": [r.value for r in IntensityRef],
                    },
                    "justification": {"type": "string"},
                },
                "required": [
                    "date",
                    "type",
                    "volume",
                    "intensity_ref",
                    "justification",
                ],
                "additionalProperties": False,
            },
        },
    },
    "required": ["plan_rationale", "sessions"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class SkeletonSession:
    day: date
    kind: SessionType
    volume: Volume
    ref: IntensityRef
    justification: str


@dataclass(frozen=True)
class Skeleton:
    rationale: str
    sessions: tuple[SkeletonSession, ...]


class RejectedOutput(ValueError):
    """The reply cannot be kept; `code` names why. It counts as an attempt."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def parse_skeleton(text: str, first_day: date, last_day: date) -> Skeleton:
    """Only the fields of AD-9, each of the expected kind, inside the Plan's dates."""
    try:
        raw = json.loads(text)
        sessions = tuple(_session(s) for s in raw["sessions"])
        rationale = str(raw["plan_rationale"])
    except (KeyError, TypeError, ValueError) as error:
        raise RejectedOutput("MALFORMED", f"réponse illisible : {error}") from error
    if set(raw) != {"plan_rationale", "sessions"}:
        raise RejectedOutput("MALFORMED", "champs inattendus dans la réponse")
    if not sessions:
        raise RejectedOutput("MALFORMED", "aucune séance")
    for s in sessions:
        if not first_day <= s.day <= last_day:
            raise RejectedOutput("OUT_OF_PLAN", f"séance du {s.day} hors du plan")
        if s.ref not in ALLOWED_REFS[s.kind]:
            raise RejectedOutput("BAD_REF", f"{s.kind} avec la référence {s.ref}")
    return Skeleton(rationale, sessions)


def _session(raw: dict) -> SkeletonSession:
    expected = {"date", "type", "volume", "intensity_ref", "justification"}
    if set(raw) != expected:
        raise ValueError(f"champs d'une séance : {sorted(raw)}")
    kind = SessionType(raw["type"])
    if kind is SessionType.RACE:
        raise ValueError("l'Épreuve est posée par l'app")
    return SkeletonSession(
        day=date.fromisoformat(raw["date"]),
        kind=kind,
        volume=Volume(int(raw["volume"]["amount"]), VolumeUnit(raw["volume"]["unit"])),
        ref=IntensityRef(raw["intensity_ref"]),
        justification=str(raw["justification"]),
    )


# --- the number extractor (AD-7) ----------------------------------------------------

# 4:25, 1:30:00, 12,5, 12.5, 42195, 10 — not the digit of Z2 or VO2max.
NUMBER = re.compile(r"(?<![\w.,:])(\d+(?::\d{2}){1,2}|\d+(?:[.,]\d+)?)(?![\w:])")
HOURS_MINUTES = re.compile(r"(?<![\w.,:])(\d+) ?h ?(\d{2})(?!\d)")


def numbers(text: str) -> set[float]:
    """Every number of a text, normalised: m:ss and h:mm:ss in seconds, « 1 h 30 » in
    minutes and in seconds, decimals with a comma or a dot."""
    out: set[float] = set()
    for h, m in HOURS_MINUTES.findall(text):
        out.add(float(int(h) * 60 + int(m)))
        out.add(float((int(h) * 60 + int(m)) * 60))
    cleaned = HOURS_MINUTES.sub(" ", text)
    for token in NUMBER.findall(cleaned):
        if ":" in token:
            parts = [int(p) for p in token.split(":")]
            seconds = 0
            for part in parts:
                seconds = seconds * 60 + part
            out.add(float(seconds))
        else:
            out.add(float(token.replace(",", ".")))
    return out


def check_numbers(texts: Iterable[str], allowed: set[float]) -> None:
    """Reject the reply if a text holds a number absent from the facts (AR32)."""
    for text in texts:
        unknown = numbers(text) - allowed
        if unknown:
            shown = ", ".join(f"{n:g}" for n in sorted(unknown))
            raise RejectedOutput(
                "UNKNOWN_NUMBER", f"nombre absent des faits : {shown} dans « {text} »"
            )


def allowed_numbers(facts_text: str, skeleton: Skeleton, weeks: int) -> set[float]:
    """The facts given to the LLM, plus what the reply itself fixes: its own volumes,
    its dates and the week numbers of the Plan."""
    allowed = numbers(facts_text) | {float(n) for n in range(1, weeks + 1)}
    for s in skeleton.sessions:
        allowed |= {float(s.day.day), float(s.day.month)}
        if s.volume.unit is VolumeUnit.METRES:
            allowed |= {round(s.volume.amount / 1000, 1), float(s.volume.amount)}
        else:
            allowed |= {round(s.volume.amount / 60), float(s.volume.amount)}
    return allowed
