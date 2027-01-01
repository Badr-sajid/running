"""What the LLM may write, and the check that rejects the rest (AD-7, AD-9, AR32).

The LLM proposes a skeleton: per Séance a date, a type, its Blocs in references and a
justification, plus the Plan's story. The domain checks it before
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
    DraftBlock,
    DraftStep,
    InvalidSkeleton,
    SessionFormat,
    SessionType,
    VolumeUnit,
    check_format,
    check_structure,
)
from running.domain.workout import StepKind

# Types the LLM may place: the Épreuve is placed by the code alone (AD-9).
LLM_TYPES = tuple(t for t in SessionType if t is not SessionType.RACE)

FORMAT_SCHEMA = {"type": "string", "enum": [f.value for f in SessionFormat]}

# A Séance's Blocs: a list of blocks, each its steps repeated `repeat` times (1 for a
# single Bloc). The same for a generation and a request to the AI.
BLOCKS_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "repeat": {"type": "integer"},
            "steps": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string", "enum": [k.value for k in StepKind]},
                        "intensity_ref": {
                            "type": "string",
                            "enum": [r.value for r in IntensityRef],
                        },
                        "amount": {"type": "integer"},
                        "unit": {"type": "string", "enum": ["m", "s"]},
                    },
                    "required": ["kind", "intensity_ref", "amount", "unit"],
                    "additionalProperties": False,
                },
            },
        },
        "required": ["repeat", "steps"],
        "additionalProperties": False,
    },
}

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
                    "format": FORMAT_SCHEMA,
                    "blocks": BLOCKS_SCHEMA,
                    "justification": {"type": "string"},
                },
                "required": ["date", "type", "format", "blocks", "justification"],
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
    blocks: tuple[DraftBlock, ...]
    justification: str
    format: SessionFormat = SessionFormat.CLASSIC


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
        try:
            check_format(s.kind, s.format)
            check_structure(s.kind, s.blocks)
        except InvalidSkeleton as error:
            raise RejectedOutput("BAD_STRUCTURE", f"{s.day} : {error}") from error
    return Skeleton(rationale, sessions)


def _session(raw: dict) -> SkeletonSession:
    expected = {"date", "type", "format", "blocks", "justification"}
    if set(raw) != expected:
        raise ValueError(f"champs d'une séance : {sorted(raw)}")
    kind = SessionType(raw["type"])
    if kind is SessionType.RACE:
        raise ValueError("l'Épreuve est posée par l'app")
    return SkeletonSession(
        day=date.fromisoformat(raw["date"]),
        kind=kind,
        blocks=parse_blocks(raw["blocks"]),
        justification=str(raw["justification"]),
        format=SessionFormat(raw["format"]),
    )


def parse_blocks(raw: list) -> tuple[DraftBlock, ...]:
    """The Blocs as the LLM wrote them; ValueError for an unknown field or value."""
    out = []
    for block in raw:
        if set(block) != {"repeat", "steps"}:
            raise ValueError(f"champs d'un bloc : {sorted(block)}")
        steps = []
        for step in block["steps"]:
            if set(step) != {"kind", "intensity_ref", "amount", "unit"}:
                raise ValueError(f"champs d'une étape : {sorted(step)}")
            steps.append(
                DraftStep(
                    kind=StepKind(step["kind"]),
                    ref=IntensityRef(step["intensity_ref"]),
                    amount=int(step["amount"]),
                    unit=VolumeUnit(step["unit"]),
                )
            )
        out.append(DraftBlock(int(block["repeat"]), tuple(steps)))
    return tuple(out)


def blocks_json(drafts: tuple[DraftBlock, ...]) -> list[dict]:
    """The inverse of parse_blocks: Blocs shown to the LLM in its own format."""
    return [
        {
            "repeat": b.count,
            "steps": [
                {
                    "kind": s.kind.value,
                    "intensity_ref": s.ref.value,
                    "amount": s.amount,
                    "unit": s.unit.value,
                }
                for s in b.steps
            ],
        }
        for b in drafts
    ]


def structure_numbers(drafts: tuple[DraftBlock, ...]) -> set[float]:
    """What a structure fixes, so a justification may say it: repetitions, metres
    and km, seconds and minutes, and the totals of each repetition."""
    amounts: set[tuple[int, VolumeUnit]] = set()
    totals = {(work, unit): 0 for work in (True, False) for unit in VolumeUnit}
    out: set[float] = set()
    for b in drafts:
        out.add(float(b.count))
        for s in b.steps:
            amounts |= {(s.amount, s.unit), (s.amount * b.count, s.unit)}
            totals[(True, s.unit)] += s.amount * b.count * (s.kind is StepKind.ACTIVE)
            totals[(False, s.unit)] += s.amount * b.count
    amounts |= {(n, unit) for (_, unit), n in totals.items() if n}
    for n, unit in amounts:
        out.add(float(n))
        if unit is VolumeUnit.METRES:
            out |= {round(n / 1000, 1), round(n / 1000, 2)}
        else:
            out |= {float(round(n / 60)), round(n / 60, 1)}
    return out


# --- the number extractor (AD-7) ----------------------------------------------------

# 4:25, 1:30:00, 12,5, 12.5, 42195, 10 — not the digit of Z2 or VO2max.
NUMBER = re.compile(r"(?<![\w.,:])(\d+(?::\d{2}){1,2}|\d+(?:[.,]\d+)?)(?![\w:])")
# « 12km », « 45min », « 3x10 », « 2min30 »: a number stuck to its unit counts too.
GLUED = re.compile(r"(?<![\w.,:])\d[\w.,:×]*")
ORDINAL = re.compile(r"(?<!\w)\d+(?:ers?|res?|nde?s?|e|è?mes?|ièmes?|èmes?)(?!\w)")
UNIT_DIGIT = re.compile(r"(?<=[xX×hns])(?=\d)")  # x10, h05, min30, s5
HOURS_MINUTES = re.compile(r"(?<![\w.,:])(\d+) ?h ?(\d{2})(?!\d)")


def _unglued(found: re.Match[str]) -> str:
    apart = re.sub(r"(?<=\d)(?=[^\W\d_]|×)", " ", found.group())
    return UNIT_DIGIT.sub(" ", apart)


def numbers(text: str) -> set[float]:
    """Every number of a text, normalised: m:ss and h:mm:ss in seconds, « 1 h 30 » in
    minutes and in seconds, decimals with a comma or a dot."""
    out: set[float] = set()
    for h, m in HOURS_MINUTES.findall(text):
        out.add(float(int(h) * 60 + int(m)))
        out.add(float((int(h) * 60 + int(m)) * 60))
    cleaned = ORDINAL.sub(" ", HOURS_MINUTES.sub(" ", text))
    cleaned = GLUED.sub(_unglued, cleaned)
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
        allowed |= structure_numbers(s.blocks)
    return allowed
