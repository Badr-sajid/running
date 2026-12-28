"""Stories 4.7 and 4.8: the Feedback, checked, and what to do when it fails (FR14)."""

import json
from dataclasses import replace

import pytest
from support.fake_athletes import ATHLETE_ID, FixedClock
from support.llm import FakeLlm
from unit.test_api_attachment_answer import active, first_workout
from unit.test_api_run_detail import lap_for, ran

from running.application.feedback import run_feedback
from running.application.ports.llm import LlmUnavailable
from running.domain.compliance import flatten
from running.domain.feedback import parse_feedback
from running.domain.llm_output import RejectedOutput, numbers
from running.domain.plan import PlanStatus

GOOD = {
    "strength": "Tu as tenu 150 bpm de moyenne, sans à-coup.",
    "improvement": "Pars un peu plus doucement sur l'échauffement.",
    "consequence": "La prochaine séance pourra s'appuyer sur ce footing.",
}


def reply(**changes: str) -> str:
    return json.dumps(GOOD | changes)


def test_a_reply_keeps_its_three_parts() -> None:
    text = parse_feedback(reply(), numbers("150 bpm"))
    assert (text.strength, text.consequence) == (GOOD["strength"], GOOD["consequence"])


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        (None, "REFUSED"),
        ("pas du JSON", "MALFORMED"),
        (reply(improvement=" "), "MALFORMED"),
        (reply(improvement="Gagne 12 secondes au kilomètre."), "UNKNOWN_NUMBER"),
        (reply(strength="Bravo, très belle course !"), "NO_FIGURE"),
        (reply(consequence="x" * 401), "TOO_LONG"),
    ],
)
def test_a_reply_that_cannot_be_trusted_is_rejected(raw, code) -> None:
    with pytest.raises(RejectedOutput) as rejected:
        parse_feedback(raw, numbers("150 bpm"))
    assert rejected.value.code == code


def felt(value: str = "normal", *, hr_off: bool = False):
    api = active()
    laps = None
    if hr_off:  # every heart-rate Bloc run far above its range
        laps = [
            replace(lap, heartrate=(199,) * len(lap.heartrate))
            for lap in (lap_for(s) for s in flatten(first_workout(api).blocks))
        ]
    ran(api, laps=laps)
    answer = api.http.post("/feelings", json={"icu_activity_id": "i70", "value": value})
    assert answer.status_code == 201
    return api


def work(api, *replies, monotonic=None) -> FakeLlm:
    llm = FakeLlm(*replies)
    kwargs = {"monotonic": monotonic} if monotonic else {}
    run_feedback(
        api.store, api.facts, llm, FixedClock(), ATHLETE_ID, "i70", 701, **kwargs
    )
    return llm


def test_the_feeling_queues_the_feedback_and_the_screen_waits() -> None:
    api = felt()
    assert api.jobs.feedbacks == ["i70"]
    shown = api.http.get("/runs/i70/feedback").json()
    assert shown["status"] == "generating" and shown["strength"] is None
    # Sent again, the same Ressenti queues nothing more.
    api.http.post("/feelings", json={"icu_activity_id": "i70", "value": "normal"})
    assert api.jobs.feedbacks == ["i70"]


def test_a_valid_reply_is_shown_tied_to_the_seance_plan_and_goal() -> None:
    api = felt()
    llm = work(api, reply())

    shown = api.http.get("/runs/i70/feedback").json()
    assert shown == {
        "status": "ready",
        **GOOD,
        "failure_cause": None,
        "can_relaunch": False,
    }
    prompt = llm.requests[0].prompt
    assert "Séance prévue" in prompt and "semaine 1 sur" in prompt
    assert "objectif" in prompt and "Relie l'avis" in prompt
    assert llm.requests[0].usage == "feedback"
    assert llm.requests[0].effort == "low"
    (call,) = [c for _, c in api.store.memory.llm_calls if c.usage == "feedback"]
    assert (call.outcome, call.job_id) == ("ok", 701)


def test_a_rejected_reply_is_retried_with_its_reason() -> None:
    api = felt()
    llm = work(api, reply(strength="Superbe !"), reply())
    assert "chiffre" in llm.requests[1].prompt
    assert api.http.get("/runs/i70/feedback").json()["status"] == "ready"


def test_a_missed_seance_asks_what_was_missing() -> None:
    api = felt(hr_off=True)
    llm = work(api, reply())
    assert "ce qui a manqué" in llm.requests[0].prompt


def test_three_rejections_give_avis_indisponible_and_a_relaunch() -> None:
    api = felt()
    work(api, None, "illisible", reply(strength="Bravo !"))

    shown = api.http.get("/runs/i70/feedback").json()
    assert (shown["status"], shown["failure_cause"]) == ("failed", "rejected")
    assert shown["can_relaunch"] is True
    # The data and the Conformité stay readable.
    assert api.http.get("/runs/i70").json()["compliance_status"] == "evaluated"


def test_an_outage_is_an_analysis_error() -> None:
    api = felt()
    work(api, LlmUnavailable("LLM_UNAVAILABLE", "down"))
    shown = api.http.get("/runs/i70/feedback").json()
    assert (shown["status"], shown["failure_cause"]) == ("failed", "technical")


def test_the_cycle_stops_after_90_seconds() -> None:
    api = felt()
    ticks = iter([0, 50, 95])
    llm = work(api, reply(strength="Bravo !"), monotonic=lambda: next(ticks))
    assert len(llm.requests) == 1
    shown = api.http.get("/runs/i70/feedback").json()
    assert shown["failure_cause"] == "technical"


def test_two_relaunches_at_most_then_none() -> None:
    api = felt()
    for _ in range(2):
        work(api, LlmUnavailable("LLM_UNAVAILABLE", "down"))
        again = api.http.post("/runs/i70/feedback/relaunch")
        assert again.json()["status"] == "generating"
    work(api, LlmUnavailable("LLM_UNAVAILABLE", "down"))

    shown = api.http.get("/runs/i70/feedback").json()
    assert shown["can_relaunch"] is False
    refused = api.http.post("/runs/i70/feedback/relaunch")
    assert refused.status_code == 409
    assert refused.json()["code"] == "RELAUNCH_REFUSED"
    assert api.jobs.feedbacks == ["i70"] * 3


def test_stop_makes_the_avis_unavailable() -> None:
    api = felt()
    work(api, LlmUnavailable("LLM_UNAVAILABLE", "down"))
    stopped = api.http.post("/runs/i70/feedback/stop").json()
    assert stopped["status"] == "stopped"


def test_without_an_active_plan_the_feedback_is_global_and_not_relaunched() -> None:
    api = felt()
    plans = api.store.memory.plans
    for key, (who, plan) in list(plans.items()):
        plans[key] = (who, replace(plan, status=PlanStatus.CANCELLED))
    llm = work(api, LlmUnavailable("LLM_UNAVAILABLE", "down"), reply())
    assert "Avis global" in llm.requests[0].prompt
    assert "Plan :" not in llm.requests[0].prompt
    assert api.http.get("/runs/i70/feedback").json()["can_relaunch"] is False


def test_a_job_that_died_is_shown_as_an_analysis_error() -> None:
    api = felt()
    api.jobs.job_status[701] = "failed"
    shown = api.http.get("/runs/i70/feedback").json()
    assert (shown["status"], shown["failure_cause"]) == ("failed", "technical")


def test_before_the_feeling_there_is_no_feedback() -> None:
    api = active()
    ran(api)
    answer = api.http.get("/runs/i70/feedback")
    assert (answer.status_code, answer.json()["code"]) == (409, "FEELING_REQUIRED")
