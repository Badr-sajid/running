"""Story 3.4 and 3.7: the generation cycle, with a fake LLM (AD-7, FR-5)."""

import json
from datetime import date, timedelta

from support.llm import FakeLlm, history
from support.llm import good_plan as plan_json
from support.llm import too_long_run as long_run_json

from running.application.plan_generation import (
    CallLog,
    Failed,
    Generated,
    facts_text,
    generate,
)
from running.application.ports.llm import LlmUnavailable
from running.domain.guards import Guard, Preferences
from running.domain.hr_zones import to_five
from running.domain.intensity import goal_pace
from running.domain.method import choose
from running.domain.parameters import Parameters
from running.domain.plan_generation import GenerationInput, Goal
from running.domain.session import Settings

P = Parameters()
TODAY = date(2027, 1, 4)  # a Monday
DONE = history(TODAY)
GOAL = Goal(10000, 45 * 60, TODAY + timedelta(days=34), 4, ("ne pas me blesser",))
INPUT = GenerationInput(
    today=TODAY,
    goal=GOAL,
    preferences=Preferences(frozenset({1, 3, 5, 6}), 6, (), 4),
    done=DONE,
    settings=Settings(
        265, P, to_five((130, 145, 158, 170, 185)), goal_pace(2700, 10000, P)
    ),
    method=choose(list(DONE), TODAY, P),
    injuries_past="tendinite d'Achille",
)


def good_plan() -> str:
    return plan_json(TODAY, GOAL.target_day)


def too_long_run() -> str:
    return long_run_json(TODAY, GOAL.target_day)


def run(llm: FakeLlm) -> tuple[Generated | Failed, list[CallLog]]:
    logs: list[CallLog] = []
    return generate(INPUT, llm, logs.append), logs


def test_a_compliant_skeleton_becomes_a_plan_on_the_first_attempt() -> None:
    outcome, logs = run(FakeLlm(good_plan()))

    assert isinstance(outcome, Generated), outcome
    assert outcome.attempts == 1
    assert [c.outcome for c in logs] == ["ok"]
    assert all(s.blocks for s in outcome.candidate.sessions)


def test_a_guard_violation_is_never_kept_and_a_new_attempt_is_told_why() -> None:
    llm = FakeLlm(too_long_run(), good_plan())
    outcome, logs = run(llm)

    assert isinstance(outcome, Generated) and outcome.attempts == 2
    assert [c.outcome for c in logs] == ["GUARD", "ok"]
    assert "Sortie longue à 20 km" in llm.requests[1].prompt


def test_three_failures_on_a_guard_name_the_guard() -> None:
    outcome, logs = run(FakeLlm(too_long_run(), too_long_run(), too_long_run()))

    assert isinstance(outcome, Failed) and outcome.code == "GUARD"
    assert outcome.violations[0].guard is Guard.RUN_CAP
    assert len(logs) == 3


def test_a_refusal_and_an_unknown_number_each_cost_an_attempt() -> None:
    lying = json.loads(good_plan())
    lying["plan_rationale"] = "Tu vas gagner 37 secondes."
    outcome, logs = run(FakeLlm(None, json.dumps(lying), good_plan()))

    assert isinstance(outcome, Generated) and outcome.attempts == 3
    assert [c.outcome for c in logs] == ["REFUSED", "UNKNOWN_NUMBER", "ok"]


def test_an_unavailable_llm_ends_the_cycle_with_a_clear_cause() -> None:
    outcome, _ = run(FakeLlm(LlmUnavailable("LLM_QUOTA", "quota atteint")))
    assert isinstance(outcome, Failed) and outcome.code == "LLM_UNAVAILABLE"


def test_the_cycle_stops_after_five_minutes() -> None:
    clock = iter([0.0, 0.0, 400.0, 400.0])
    logs: list[CallLog] = []
    outcome = generate(
        INPUT, FakeLlm(too_long_run()), logs.append, monotonic=lambda: next(clock)
    )
    assert isinstance(outcome, Failed) and outcome.code == "TIMEOUT"


def test_every_call_is_logged_with_model_tokens_cost_and_attempt() -> None:
    _, (log,) = run(FakeLlm(good_plan()))
    assert (log.model, log.input_tokens, log.output_tokens, log.attempt) == (
        "claude-opus-5-5",
        3000,
        8000,
        1,
    )
    # 3 000 × 4 $ + 8 000 × 20 $ per million tokens, at 0.9 € per dollar
    assert round(log.cost_eur, 4) == round(0.172 * 0.9, 4)


def test_injuries_and_secondary_goals_reach_the_llm() -> None:
    facts = facts_text(INPUT)
    assert "tendinite d'Achille" in facts and "ne pas me blesser" in facts
