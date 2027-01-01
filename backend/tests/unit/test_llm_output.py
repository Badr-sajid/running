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
from running.domain.workout import StepKind

FIRST, LAST = date(2027, 1, 5), date(2027, 3, 1)


def step(kind: str, ref: str, amount: int, unit: str = "s") -> dict:
    return {"kind": kind, "intensity_ref": ref, "amount": amount, "unit": unit}


# The LLM's own structure: 20 min of warm-up, 6 × 800 m in I, 12 min of cool-down.
SIX_800 = [
    {"repeat": 1, "steps": [step("warmup", "Z2", 1200)]},
    {
        "repeat": 6,
        "steps": [step("active", "I", 800, "m"), step("recovery", "Z1", 120)],
    },
    {"repeat": 1, "steps": [step("cooldown", "Z1", 720)]},
]


def reply(**overrides) -> str:
    session = {
        "date": "2027-01-07",
        "type": "interval",
        "format": "classic",
        "blocks": SIX_800,
        "justification": "Six fois 800 m pour la VO2max.",
    }
    session.update(overrides)
    return json.dumps({"plan_rationale": "Récit.", "sessions": [session]})


def test_a_reply_holds_only_the_fields_of_the_skeleton() -> None:
    skeleton = parse_skeleton(reply(), FIRST, LAST)
    (s,) = skeleton.sessions
    assert s.kind is SessionType.INTERVAL
    warmup, fractions, cooldown = s.blocks
    assert warmup.steps[0].kind is StepKind.WARMUP and warmup.steps[0].amount == 1200
    assert fractions.count == 6 and fractions.steps[0].amount == 800
    assert cooldown.steps[0].amount == 720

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
    easy_only = [{"repeat": 1, "steps": [step("active", "E", 3000, "m")]}]
    with pytest.raises(RejectedOutput) as ref:
        parse_skeleton(reply(blocks=easy_only), FIRST, LAST)
    assert ref.value.code == "BAD_STRUCTURE"


@pytest.mark.parametrize(
    "blocks",
    [
        [],  # no Bloc at all
        [{"repeat": 31, "steps": [step("active", "I", 400, "m")]}],  # too many
        [{"repeat": 0, "steps": [step("active", "I", 400, "m")]}],
        [{"repeat": 2, "steps": []}],
        [  # a recovery at a fast pace
            {
                "repeat": 5,
                "steps": [step("active", "I", 400, "m"), step("recovery", "T", 60)],
            }
        ],
        [  # a warm-up of 45 min
            {"repeat": 1, "steps": [step("warmup", "Z2", 2700)]},
            {"repeat": 5, "steps": [step("active", "I", 1000, "m")]},
        ],
        [{"repeat": 1, "steps": [step("active", "T", 1200)]}],  # threshold in interval
        [{"repeat": 1, "steps": [step("active", "I", 5, "s")]}],  # a 5 s Bloc
    ],
)
def test_a_structure_out_of_its_bounds_is_rejected(blocks) -> None:
    """The LLM writes the structure; the code still refuses a risky or meaningless
    one, and the attempt is told why."""
    with pytest.raises(RejectedOutput) as rejected:
        parse_skeleton(reply(blocks=blocks), FIRST, LAST)
    assert rejected.value.code in ("BAD_STRUCTURE", "MALFORMED")


def test_an_unknown_field_in_a_bloc_is_malformed() -> None:
    bad = [{"repeat": 1, "steps": [{**step("active", "I", 800, "m"), "pace": 240}]}]
    with pytest.raises(RejectedOutput) as rejected:
        parse_skeleton(reply(blocks=bad), FIRST, LAST)
    assert rejected.value.code == "MALFORMED"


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


def test_a_session_may_cite_the_numbers_of_its_own_blocs() -> None:
    skeleton = parse_skeleton(reply(), FIRST, LAST)
    allowed = allowed_numbers("", skeleton, weeks=8)
    check_numbers(
        [
            "6 × 800 m, soit 4,8 km de fractions, après 20 min d'échauffement et avec "
            "2 min de récupération, puis 12 min de retour au calme."
        ],
        allowed,
    )
    with pytest.raises(RejectedOutput):
        check_numbers(["8 × 400 m."], allowed)


def test_the_llm_names_a_format_that_fits_the_type() -> None:
    """Badr, 2027-01-01: varied Séances, each format inside the types it fits."""
    (s,) = parse_skeleton(reply(format="long_intervals"), FIRST, LAST).sessions
    assert s.format.value == "long_intervals"
    with pytest.raises(RejectedOutput) as wrong:
        parse_skeleton(reply(format="fast_finish"), FIRST, LAST)
    assert wrong.value.code == "BAD_STRUCTURE"
    with pytest.raises(RejectedOutput) as unknown:
        parse_skeleton(reply(format="marche"), FIRST, LAST)
    assert unknown.value.code == "MALFORMED"


@pytest.mark.parametrize(
    "text",
    ["cours 99km", "tiens 77min", "fais 9x10", "99×1000m", "à 99km/h", "99min30"],
)
def test_a_number_stuck_to_its_unit_is_checked_too(text: str) -> None:
    with pytest.raises(RejectedOutput):
        check_numbers([text], set())


@pytest.mark.parametrize("text", ["en Z2", "la VO2max", "ta 2e semaine", "le 1er bloc"])
def test_a_name_or_a_rank_is_no_number(text: str) -> None:
    assert numbers(text) == set()


def test_a_stuck_number_reads_like_a_spaced_one() -> None:
    for stuck, spaced in [
        ("12km", "12 km"),
        ("45min", "45 min"),
        ("3x10", "3 x 10"),
        ("5×1000m", "5 × 1000 m"),
        ("4:25/km", "4:25 /km"),
        ("2min30", "2 min 30"),
    ]:
        assert numbers(stuck) == numbers(spaced) != set(), stuck
