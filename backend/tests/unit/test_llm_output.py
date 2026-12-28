"""Story 3.4: the LLM proposes, the domain checks (AD-7, AD-9, AR32, AR34)."""

import json
from datetime import date

import pytest

from running.domain.llm_output import (
    RejectedOutput,
    allowed_numbers,
    check_numbers,
    numbers,
    parse_skeleton,
)
from running.domain.session import SessionType

FIRST, LAST = date(2027, 1, 5), date(2027, 3, 1)


def reply(**overrides) -> str:
    session = {
        "date": "2027-01-07",
        "type": "interval",
        "volume": {"amount": 5000, "unit": "m"},
        "intensity_ref": "I",
        "justification": "Fractionné de 5 km pour la VO2max.",
    }
    session.update(overrides)
    return json.dumps({"plan_rationale": "Récit.", "sessions": [session]})


def test_a_reply_holds_only_the_fields_of_the_skeleton() -> None:
    skeleton = parse_skeleton(reply(), FIRST, LAST)
    (s,) = skeleton.sessions
    assert s.kind is SessionType.INTERVAL and s.volume.amount == 5000

    with pytest.raises(RejectedOutput) as extra:
        parse_skeleton(reply(pace="4:05"), FIRST, LAST)
    assert extra.value.code == "MALFORMED"


def test_the_llm_never_places_the_race() -> None:
    with pytest.raises(RejectedOutput):
        parse_skeleton(reply(type="race", intensity_ref="GOAL"), FIRST, LAST)


def test_a_session_outside_the_plan_or_with_a_wrong_reference_is_rejected() -> None:
    with pytest.raises(RejectedOutput) as outside:
        parse_skeleton(reply(date="2027-03-02"), FIRST, LAST)
    assert outside.value.code == "OUT_OF_PLAN"
    with pytest.raises(RejectedOutput) as ref:
        parse_skeleton(reply(intensity_ref="E"), FIRST, LAST)
    assert ref.value.code == "BAD_REF"


def test_not_json_is_rejected() -> None:
    with pytest.raises(RejectedOutput):
        parse_skeleton("voici ton plan", FIRST, LAST)


def test_the_extractor_normalises_paces_durations_and_decimals() -> None:
    assert numbers("4:25 /km, 1 h 30, 12,5 km et 10 %") == {
        265.0,
        90.0,
        5400.0,
        12.5,
        10.0,
    }
    assert numbers("zone Z2, VO2max") == set()


def test_a_number_absent_from_the_facts_rejects_the_reply() -> None:
    facts = "Seuil d'allure : 4:25 /km. Volume : 40 km par semaine."
    skeleton = parse_skeleton(reply(), FIRST, LAST)
    allowed = allowed_numbers(facts, skeleton, weeks=8)

    check_numbers(["Ton seuil de 4:25 et tes 40 km, en semaine 3."], allowed)
    with pytest.raises(RejectedOutput) as rejected:
        check_numbers(["Vise 4:10 au kilomètre."], allowed)
    assert rejected.value.code == "UNKNOWN_NUMBER"


def test_a_session_may_cite_its_own_volume() -> None:
    skeleton = parse_skeleton(reply(), FIRST, LAST)
    check_numbers(["Fractionné de 5 km."], allowed_numbers("", skeleton, weeks=8))
