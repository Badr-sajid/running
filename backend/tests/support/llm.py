"""A fake LLM and synthetic Plan skeletons for the generation tests (AR30)."""

import json
from datetime import date, timedelta

from running.application.ports.llm import LlmReply, LlmRequest
from running.domain.guards import DoneRun
from running.domain.intensity import IntensityRef
from running.domain.llm_output import blocks_json
from running.domain.session import SessionType, Volume, VolumeUnit, standard


def history(first_monday: date, weeks: int = 4) -> tuple[DoneRun, ...]:
    """About 35 km a week, Tuesday, Thursday, Saturday, Sunday, before first_monday."""
    return tuple(
        DoneRun(first_monday - timedelta(weeks=w) + timedelta(days=d), km * 1000)
        for w in range(1, weeks + 1)
        for d, km in ((1, 8), (3, 8), (5, 7), (6, 12))
    )


def week(monday: date, scale: float = 1.0) -> list[dict]:
    def km(n: float) -> dict:
        return {"amount": round(n * scale) * 1000, "unit": "m"}

    return [
        _s(monday + timedelta(days=1), "easy", km(8), "Z2", "Footing facile."),
        _s(
            monday + timedelta(days=3),
            "threshold",
            {"amount": 1000, "unit": "s"},
            "T",
            "Seuil pour l'endurance.",
        )
        if scale == 1
        else _s(monday + timedelta(days=3), "easy", km(8), "Z2", "Footing."),
        _s(monday + timedelta(days=5), "easy", km(7), "E", "Footing."),
        _s(monday + timedelta(days=6), "long", km(12), "E", "Sortie longue."),
    ]


def blocks(kind: str, volume: dict, ref: str) -> list[dict]:
    """The Blocs the LLM writes, here in the code's plain structure (`standard`)."""
    drafts = standard(
        SessionType(kind),
        Volume(volume["amount"], VolumeUnit(volume["unit"])),
        IntensityRef(ref),
    )
    return blocks_json(drafts)


def _s(day: date, kind: str, volume: dict, ref: str, why: str) -> dict:
    return {
        "date": day.isoformat(),
        "type": kind,
        "format": "classic",
        "blocks": blocks(kind, volume, ref),
        "justification": why,
    }


def good_plan(first_monday: date, target_day: date) -> str:
    """Three normal weeks, a light one, then normal again, up to the target day."""
    sessions = []
    for w, scale in enumerate((1, 1, 1, 0.6, 1)):
        sessions += week(first_monday + timedelta(weeks=w), scale)
    sessions = [s for s in sessions if s["date"] <= target_day.isoformat()]
    return json.dumps({"plan_rationale": "Progression douce.", "sessions": sessions})


def too_long_run(first_monday: date, target_day: date) -> str:
    plan = json.loads(good_plan(first_monday, target_day))
    plan["sessions"][3]["blocks"][0]["steps"][0]["amount"] = 20000
    return json.dumps(plan)


class FakeLlm:
    """Recorded replies, in order; an exception is raised instead of replying."""

    def __init__(self, *replies: str | None | Exception) -> None:
        self.replies = list(replies)
        self.requests: list[LlmRequest] = []

    def complete(self, request: LlmRequest) -> LlmReply:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return LlmReply(reply, "claude-opus-5-5", 3000, 8000, 0, 0, 40.0)


def race_plan(first_monday: date, race_day: date) -> str:
    """Normal weeks, then a 2-week taper (story 5.2) up to the day before the race:
    volume about halved, as many Séances, a quality one in the first taper week."""
    taper = race_day - timedelta(days=race_day.weekday()) - timedelta(weeks=1)
    sessions = []
    monday = first_monday
    while monday < taper:
        sessions += week(monday)
        monday += timedelta(weeks=1)

    def at(day: int, kind: str, amount: int, unit: str, ref: str) -> dict:
        volume = {"amount": amount, "unit": unit}
        return _s(taper + timedelta(days=day), kind, volume, ref, "Affûtage.")

    sessions += [
        at(1, "easy", 5000, "m", "Z2"),
        at(3, "threshold", 600, "s", "T"),
        at(5, "easy", 4000, "m", "E"),
        at(6, "long", 7000, "m", "E"),
        at(8, "easy", 5000, "m", "Z2"),
        at(10, "easy", 4000, "m", "Z2"),
        at(12, "easy", 3000, "m", "E"),
    ]
    sessions = [s for s in sessions if s["date"] < race_day.isoformat()]
    return json.dumps(
        {"plan_rationale": "Affûtage avant l'épreuve.", "sessions": sessions}
    )
