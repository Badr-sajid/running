"""Story 4.19: « Mes notes », kept for the run, never in a prompt (AD-7, AR32)."""

import logging

from support.fake_athletes import ATHLETE_ID, FixedClock
from support.llm import FakeLlm
from unit.test_api_attachment_answer import active
from unit.test_api_run_detail import ran
from unit.test_feedback import reply

from running.application.feedback import run_feedback

SECRET = "genou droit un peu raide après la côte"


def test_a_note_is_saved_and_read_back_on_a_planned_or_free_run() -> None:
    api = active()
    ran(api)
    assert api.http.get("/runs/i70/note").json() == {"text": ""}
    saved = api.http.put("/runs/i70/note", json={"text": f"  {SECRET}  "})
    assert saved.json() == {"text": SECRET}
    assert api.http.get("/runs/i70/note").json() == {"text": SECRET}


def test_a_note_too_long_or_on_an_unknown_run_is_refused() -> None:
    api = active()
    ran(api)
    long = api.http.put("/runs/i70/note", json={"text": "x" * 2001})
    assert (long.status_code, long.json()["code"]) == (422, "NOTE_TOO_LONG")
    assert api.http.put("/runs/nope/note", json={"text": "x"}).status_code == 404


def test_a_note_never_reaches_the_prompt_nor_the_logs(caplog) -> None:
    caplog.set_level(logging.DEBUG)
    api = active()
    ran(api)
    api.http.put("/runs/i70/note", json={"text": SECRET})
    api.http.post("/feelings", json={"icu_activity_id": "i70", "value": "easy"})
    llm = FakeLlm(reply())
    run_feedback(api.store, api.facts, llm, FixedClock(), ATHLETE_ID, "i70", 701)

    request = llm.requests[0]
    assert SECRET not in request.prompt and SECRET not in request.system
    assert SECRET not in caplog.text
