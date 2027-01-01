"""Story 6.7: « Demander un changement à l'IA », one week, the same guards as by
hand, a proposal to confirm (FR22, AD-4, AD-12)."""

import json
from dataclasses import replace
from datetime import date
from uuid import UUID

from support.fake_athletes import ATHLETE_ID, FixedClock
from support.llm import FakeLlm, blocks
from unit.test_api_attachment_answer import active
from unit.test_api_sick import ran_before

from running.application.ai_edit import run_ai_edit
from running.application.ports.llm import LlmUnavailable
from running.domain.plan import PlanStatus
from running.domain.recovery import Marks
from running.domain.session import PlannedStep, Volume, VolumeUnit

SUNDAY = date(2027, 1, 3)  # the long run of week 1


def reply(scope="ok", week=1, sessions=None, why="Moins long, pour récupérer.") -> str:
    return json.dumps(
        {"scope": scope, "week": week, "why": why, "sessions": sessions or []}
    )


def long_run(metres: int, day: date = SUNDAY) -> dict:
    return {
        "date": day.isoformat(),
        "type": "long",
        "format": "classic",
        "blocks": blocks("long", {"amount": metres, "unit": "m"}, "E"),
    }


def ask(api, *replies, instruction="réduis la sortie longue de la semaine 1"):
    llm = FakeLlm(*replies)
    out = run_ai_edit(
        api.store, api.facts, llm, FixedClock(), ATHLETE_ID, instruction, 900
    )
    return out, llm, api.store.memory.progress.get(900)


def world():
    api = active()
    ran_before(api)
    return api


def sunday(api):
    return next(w for w in api.store.memory.workouts.values() if w.day == SUNDAY)


def test_the_request_is_queued_and_the_waiting_screen_follows_the_job() -> None:
    api = world()
    accepted = api.http.post("/ai-edits", json={"instruction": "réduis la semaine 1"})
    assert accepted.status_code == 202
    assert api.jobs.ai_edits == ["réduis la semaine 1"]
    empty = api.http.post("/ai-edits", json={"instruction": "  "})
    assert empty.json()["code"] == "INSTRUCTION_EMPTY"


def test_an_answer_becomes_a_proposal_waiting_with_its_why() -> None:
    api = world()
    out, llm, progress = ask(api, reply(sessions=[long_run(9000)]))
    assert out.startswith("proposal:") and progress[3] == out
    (proposal,) = api.http.get("/pending-actions").json()["proposals"]
    assert proposal["kind"] == "ai_edit" and proposal["auto_open"] is False
    assert proposal["why"] == "Moins long, pour récupérer."
    (change,) = proposal["changes"]
    assert (change["day"], change["after_name"]) == (
        SUNDAY.isoformat(),
        "Sortie longue 9 km",
    )
    assert proposal["expires_on"] == "2026-12-27"
    assert sunday(api).distance_m == 12000  # nothing before « Confirmer »
    confirmed = api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    assert confirmed.status_code == 204
    assert sunday(api).volume == Volume(9000, VolumeUnit.METRES)
    assert api.store.memory.outbox[-1]["operation"] == "upsert"


def test_out_of_scope_says_where_to_go_and_costs_no_attempt() -> None:
    api = world()
    for scope in ("multiple_weeks", "add", "remove", "goal", "ambiguous"):
        out, llm, progress = ask(api, reply(scope=scope, week=None))
        assert out == f"SCOPE_{scope.upper()}" and progress[4] == out
        assert len(llm.requests) == 1
    assert api.http.get("/pending-actions").json()["proposals"] == []


def test_a_safety_cap_crossed_is_rejected_then_named_after_three_failures() -> None:
    api = world()
    out, llm, progress = ask(
        api,
        *(reply(sessions=[long_run(14000)]) for _ in range(3)),
        instruction="allonge la sortie longue",
    )
    assert out == "GUARD_RUN_CAP"
    assert len(llm.requests) == 3
    assert "Garde-fou franchi" in llm.requests[1].prompt
    assert sunday(api).distance_m == 12000


def test_a_wrong_answer_is_told_why_and_the_next_one_kept() -> None:
    api = world()
    out, llm, _ = ask(
        api,
        reply(sessions=[long_run(9000, date(2027, 1, 4))]),  # no Séance that day
        reply(sessions=[long_run(9000)]),
    )
    assert out.startswith("proposal:")
    assert "pas une séance modifiable" in llm.requests[1].prompt


def test_a_seance_changed_since_makes_the_request_one_to_redo() -> None:
    api = world()
    ask(api, reply(sessions=[long_run(9000)]))
    (proposal,) = api.http.get("/pending-actions").json()["proposals"]
    w = sunday(api)
    api.store.memory.workouts[w.id] = replace(
        w, volume=Volume(11000, VolumeUnit.METRES)
    )
    stale = api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    assert (stale.status_code, stale.json()["code"]) == (409, "PROPOSAL_STALE")
    assert "refais ta demande" in stale.json()["detail"]
    assert sunday(api).volume.amount == 11000
    stored = api.store.memory.proposals[UUID(proposal["id"])][1]
    assert stored.status.value == "obsolete"


def test_an_outage_ends_the_cycle_with_its_code() -> None:
    api = world()
    out, _, progress = ask(api, LlmUnavailable("TIMEOUT", "no answer"))
    assert out == "LLM_UNAVAILABLE" and progress[4] == out


def test_a_seance_lightened_for_fatigue_is_not_made_heavier_by_the_ai() -> None:
    api = world()
    w = sunday(api)
    api.store.memory.workouts[w.id] = replace(
        w, snapshot={**w.snapshot, "adjusted": "overload", "adjusted_on": "2026-12-27"}
    )
    out, llm, _ = ask(api, *(reply(sessions=[long_run(12500)]) for _ in range(3)))
    assert out == "GUARD_LIGHTENED"
    assert "à partir du 03/01" in llm.requests[1].prompt
    # Shorter is accepted, and does not lift the 7 days.
    ask(api, reply(sessions=[long_run(9000)]))
    (p,) = api.http.get("/pending-actions").json()["proposals"]
    api.http.post(f"/proposals/{p['id']}/confirmation", json={"digest": p["digest"]})
    assert sunday(api).distance_m == 9000
    out, _, _ = ask(api, *(reply(sessions=[long_run(10000)]) for _ in range(3)))
    assert out == "GUARD_LIGHTENED"


def test_no_race_pace_from_the_ai_in_mode_reprise() -> None:
    api = world()
    (plan,) = [
        p for _, p in api.store.memory.plans.values() if p.status is PlanStatus.ACTIVE
    ]
    api.store.memory.plans[plan.id] = (
        ATHLETE_ID,
        replace(
            plan,
            recovery=Marks(
                date(2026, 12, 27),
                date(2026, 12, 6),
                date(2026, 11, 30),
                40000,
                14000,
            ),
        ),
    )
    race_pace = {
        **long_run(5000),
        "type": "race_pace",
        "format": "classic",
        "blocks": blocks("race_pace", {"amount": 5000, "unit": "m"}, "GOAL"),
    }
    out, _, _ = ask(api, *(reply(sessions=[race_pace]) for _ in range(3)))
    assert out == "GUARD_RECOVERY"


def test_the_ai_may_restructure_a_seance_and_its_blocs_are_kept() -> None:
    """Badr, 2026-12-31: the AI writes the whole structure, here a long run with an
    easy start and a steadier end; the code only checks and resolves it."""
    api = world()
    structured = {
        "date": SUNDAY.isoformat(),
        "type": "long",
        "format": "classic",
        "blocks": [
            {
                "repeat": 1,
                "steps": [
                    {
                        "kind": "warmup",
                        "intensity_ref": "Z1",
                        "amount": 600,
                        "unit": "s",
                    },
                    {
                        "kind": "active",
                        "intensity_ref": "E",
                        "amount": 9000,
                        "unit": "m",
                    },
                ],
            }
        ],
    }
    out, llm, _ = ask(api, reply(sessions=[structured]))
    assert out.startswith("proposal:")
    assert '"kind": "active"' in llm.requests[0].prompt  # the current Blocs shown
    (proposal,) = api.http.get("/pending-actions").json()["proposals"]
    api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    warmup, work = sunday(api).blocks
    assert isinstance(warmup, PlannedStep) and warmup.duration_s == 600
    assert isinstance(work, PlannedStep) and work.distance_m == 9000


def test_an_answer_of_another_shape_costs_an_attempt_never_a_crash() -> None:
    api = world()
    bad = json.dumps({"scope": "ok", "week": 1, "why": "x"})  # no sessions
    worse = reply(sessions=["lundi"])
    out, llm, _ = ask(api, bad, worse, reply(sessions=[long_run(9000)]))
    assert out.startswith("proposal:")
