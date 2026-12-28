"""A fake LLM and synthetic Plan skeletons for the generation tests (AR30)."""

import json
from datetime import date, timedelta

from running.application.ports.llm import LlmReply, LlmRequest
from running.domain.guards import DoneRun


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


def _s(day: date, kind: str, volume: dict, ref: str, why: str) -> dict:
    return {
        "date": day.isoformat(),
        "type": kind,
        "volume": volume,
        "intensity_ref": ref,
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
    plan["sessions"][3]["volume"]["amount"] = 20000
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
