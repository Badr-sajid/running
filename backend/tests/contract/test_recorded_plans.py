"""The CI's LLM (AD-7, story 3.4): real replies of the AR70 trial, replayed.

No call to the API in the CI: each recorded reply goes through the same checks as a
live one (format, numbers, Blocs, guards, Méthode bands) for the same synthetic runner
and Objectif, on the day it was recorded. A change of a guard or of the prompt rules
that would refuse yesterday's good Plans shows here.
"""

import json
import sys
from datetime import date
from pathlib import Path

import pytest
from support.llm import FakeLlm

from running.application.plan_generation import Generated, generate

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from trial_generation import GOALS, trial_input  # noqa: E402

RECORDED = json.loads((ROOT / "tests/fixtures/llm/plan_replies.json").read_text())


def _index(entry: dict) -> int:
    if "index" in entry:
        return entry["index"]
    return next(i for i, g in enumerate(GOALS) if g[0] == entry["goal"])


@pytest.mark.parametrize("entry", RECORDED, ids=lambda e: e["goal"])
def test_a_recorded_plan_still_passes_every_check(entry: dict) -> None:
    inp = trial_input(date.fromisoformat(entry["today"]), _index(entry))
    outcome = generate(inp, FakeLlm(entry["reply"]), lambda _: None)
    assert isinstance(outcome, Generated), outcome
    assert outcome.candidate.sessions[-1].day <= inp.goal.target_day
