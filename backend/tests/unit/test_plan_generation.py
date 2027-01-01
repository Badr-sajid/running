"""Story 3.4 and 3.7: the generation cycle, with a fake LLM (AD-7, FR-5)."""

import json
from dataclasses import replace
from datetime import date, timedelta

from support.llm import FakeLlm, blocks, history
from support.llm import good_plan as plan_json
from support.llm import race_plan as race_plan_json
from support.llm import too_long_run as long_run_json

from running.application.plan_generation import (
    CallLog,
    Failed,
    Generated,
    facts_text,
    generate,
)
from running.application.ports.llm import LlmUnavailable
from running.domain.guards import DoneRun, Guard, PlannedSession, Preferences, check
from running.domain.hr_zones import to_five
from running.domain.intensity import IntensityRef, goal_pace
from running.domain.method import choose
from running.domain.parameters import Parameters
from running.domain.plan_generation import GenerationInput, Goal
from running.domain.session import (
    PlannedRepeat,
    PlannedStep,
    SessionType,
    Settings,
    Volume,
    VolumeUnit,
)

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
    outcome, _ = run(FakeLlm(LlmUnavailable("LLM_TIMEOUT", "délai dépassé")))
    assert isinstance(outcome, Failed) and outcome.code == "TIMEOUT"


def ticking(*times: float):
    """A monotonic clock read in turn, then frozen on its last value."""
    seen = list(times)
    return lambda: seen.pop(0) if len(seen) > 1 else seen[0]


def test_out_of_time_after_refusals_names_the_guard_not_the_delay() -> None:
    logs: list[CallLog] = []
    # attempt 1 takes 110 s, attempt 2 88 s (as on the VPS): 102 s left < 110 s
    clock = ticking(0.0, 0.0, 110.0, 110.0, 198.0, 198.0)
    outcome = generate(
        INPUT,
        FakeLlm(too_long_run(), too_long_run(), good_plan()),
        logs.append,
        monotonic=clock,
    )
    assert isinstance(outcome, Failed) and outcome.code == "GUARD"
    assert outcome.violations[0].guard is Guard.RUN_CAP
    # the third attempt would not have finished in time: never started
    assert [c.outcome for c in logs] == ["GUARD", "GUARD"]


def test_a_refused_attempt_keeps_why_for_the_operator() -> None:
    _, logs = run(FakeLlm(too_long_run(), good_plan()))
    assert logs[0].outcome == "GUARD" and "sortie" in logs[0].detail.lower()


def test_an_llm_timeout_after_refusals_names_the_guard() -> None:
    outcome, logs = run(
        FakeLlm(too_long_run(), LlmUnavailable("LLM_TIMEOUT", "délai dépassé"))
    )
    assert isinstance(outcome, Failed) and outcome.code == "GUARD"
    assert [c.outcome for c in logs] == ["GUARD", "LLM_TIMEOUT"]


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


# --- story 5.1: the Épreuve ------------------------------------------------------

RACE = replace(INPUT, goal=replace(GOAL, race=True))


def race_plan() -> str:
    return race_plan_json(TODAY, GOAL.target_day)


def test_the_app_sets_the_race_on_its_day_at_race_pace() -> None:
    outcome = generate(RACE, FakeLlm(race_plan()), [].append)

    assert isinstance(outcome, Generated), outcome
    race = outcome.candidate.sessions[-1]
    assert (race.day, race.kind, race.ref) == (
        GOAL.target_day,
        SessionType.RACE,
        IntensityRef.GOAL,
    )
    assert race.distance_m == GOAL.distance_m
    (step,) = race.blocks
    assert step.pace == RACE.settings.goal


def test_a_seance_on_race_day_from_the_llm_is_rejected() -> None:
    llm = FakeLlm(good_plan(), race_plan())
    outcome = generate(RACE, llm, [].append)
    assert isinstance(outcome, Generated) and outcome.attempts == 2
    assert "jour de l'Épreuve" in llm.requests[1].prompt


def test_the_race_escapes_the_guards_and_is_no_reference() -> None:
    sunday = Preferences(frozenset({6}), 6, (), 1)
    race = PlannedSession(GOAL.target_day, SessionType.RACE, 42195, 4 * 3600)
    done = [DoneRun(GOAL.target_day - timedelta(days=7 * w), 12000) for w in (1, 2)]
    after = GOAL.target_day + timedelta(days=7)
    easy = PlannedSession(after, SessionType.EASY, 8000, 0)
    assert check(done, [race, easy], sunday, P) == []  # no day, max, cap nor volume
    long = PlannedSession(after, SessionType.LONG, 20000, 0)
    guards = {v.guard for v in check(done, [race, long], sunday, P)}
    assert Guard.RUN_CAP in guards  # 20 km against 12, not against the race


def test_a_target_date_gets_no_special_seance() -> None:
    outcome, _ = run(FakeLlm(good_plan()))
    assert SessionType.RACE not in {s.kind for s in outcome.candidate.sessions}
    assert "pas une épreuve" in facts_text(INPUT)
    assert "ne prévois aucune séance ce jour-là" in facts_text(RACE)


def test_the_llm_is_told_the_taper() -> None:
    text = facts_text(RACE)
    assert "affûtage à partir du lundi 2027-01-25 (2 semaines" in text
    assert "baisse de 41 à 60 %" in text


def test_a_race_plan_without_taper_is_rejected_naming_it() -> None:
    flat = json.loads(race_plan())
    taper = "2027-01-25"
    for s in flat["sessions"]:
        if s["date"] >= taper and s["type"] in ("easy", "long"):
            s["blocks"] = blocks(s["type"], {"amount": 12000, "unit": "m"}, "E")
    outcome = generate(RACE, FakeLlm(*[json.dumps(flat)] * 3), [].append)
    assert isinstance(outcome, Failed)
    assert any(v.guard is Guard.TAPER for v in outcome.violations)


def test_a_week_short_of_the_chosen_number_is_refused_and_told() -> None:
    # Badr chose 4 Séances a week (2026-12-31): a full week with 3 is a Plan to redo.
    short = json.loads(good_plan())
    second = TODAY + timedelta(days=7)
    gone = next(
        s
        for s in short["sessions"]
        if second <= date.fromisoformat(s["date"]) < second + timedelta(days=7)
        and s["type"] != "long"
    )
    short["sessions"].remove(gone)
    llm = FakeLlm(json.dumps(short), good_plan())
    outcome, logs = run(llm)

    assert isinstance(outcome, Generated) and outcome.attempts == 2
    assert [c.outcome for c in logs] == ["GUARD", "ok"]
    assert (
        "Semaine du 11/01 : 3 séances au lieu de 4 demandées." in llm.requests[1].prompt
    )
    first = llm.requests[0].prompt
    assert "chaque semaine a exactement 4 séances" in first
    # Badr: constructive Séances, never shortened to fit one more (2026-12-31).
    assert "chaque séance a un vrai rôle dans la semaine" in first
    assert "raccourcis" not in first


def test_the_llm_structures_its_seances_and_the_code_keeps_it() -> None:
    """Badr, 2026-12-31: the LLM writes the warm-up, the work and the cool-down; the
    code no longer adds its own."""
    plan = json.loads(good_plan())
    threshold = next(s for s in plan["sessions"] if s["type"] == "threshold")
    threshold["blocks"] = [
        {"repeat": 1, "steps": [_step("warmup", "Z2", 1200)]},
        {
            "repeat": 2,
            "steps": [_step("active", "T", 480), _step("recovery", "Z1", 120)],
        },
        {"repeat": 1, "steps": [_step("cooldown", "Z1", 480)]},
    ]
    outcome, _ = run(FakeLlm(json.dumps(plan)))
    assert isinstance(outcome, Generated), outcome
    built = next(
        s for s in outcome.candidate.sessions if s.day.isoformat() == threshold["date"]
    )
    warmup, work, cooldown = built.blocks
    assert isinstance(warmup, PlannedStep) and warmup.duration_s == 1200
    assert isinstance(work, PlannedRepeat) and work.count == 2
    assert isinstance(cooldown, PlannedStep) and cooldown.duration_s == 480
    assert built.volume == Volume(960, VolumeUnit.SECONDS)


def test_a_structure_refused_by_the_code_costs_an_attempt_and_is_told() -> None:
    plan = json.loads(good_plan())
    threshold = next(s for s in plan["sessions"] if s["type"] == "threshold")
    bad = dict(plan)
    bad["sessions"] = [
        {**s, "blocks": [{"repeat": 1, "steps": [_step("warmup", "Z2", 3600)]}]}
        if s is threshold
        else s
        for s in plan["sessions"]
    ]
    llm = FakeLlm(json.dumps(bad), json.dumps(plan))
    outcome, _ = run(llm)
    assert isinstance(outcome, Generated) and outcome.attempts == 2
    assert "Ta proposition précédente a été refusée" in llm.requests[1].prompt


def test_the_prompt_no_longer_says_the_app_adds_a_warm_up() -> None:
    llm = FakeLlm(good_plan())
    run(llm)
    assert "l'application ajoute" not in llm.requests[0].prompt
    assert "blocks" in llm.requests[0].prompt


def _step(kind: str, ref: str, amount: int, unit: str = "s") -> dict:
    return {"kind": kind, "intensity_ref": ref, "amount": amount, "unit": unit}


def test_the_format_names_the_seance_and_the_prompt_offers_them_all() -> None:
    plan = json.loads(good_plan())
    threshold = next(s for s in plan["sessions"] if s["type"] == "threshold")
    threshold["format"] = "cruise_intervals"
    llm = FakeLlm(json.dumps(plan))
    outcome, _ = run(llm)
    assert isinstance(outcome, Generated), outcome
    built = next(
        s for s in outcome.candidate.sessions if s.day.isoformat() == threshold["date"]
    )
    assert built.format.value == "cruise_intervals"
    prompt = llm.requests[0].prompt
    for word in ("hills", "strides", "test", "pyramid", "fartlek", "fast_finish"):
        assert word in prompt
