"""Story 5.6: the next Plan starts from the last Bilan (FR3, NFR10)."""

from dataclasses import replace
from datetime import date

import pytest
from support.fakes import ATHLETE
from unit.test_advance_calendar import at
from unit.test_attach_runs import active_world, attach
from unit.test_plan_generation import INPUT
from unit.test_review import bilan, ended_world, give, run_on

from running.application.plan_generation import facts_text
from running.application.review import ReviewError, previous_review
from running.domain.feeling import Feeling
from running.domain.plan_generation import PreviousPlan


def previous(world):
    return previous_review(world.store, world.facts, world.clock, ATHLETE)


def test_a_first_plan_has_no_bilan_and_cites_none() -> None:
    world, _ = active_world()
    world.m.plans.clear()
    assert previous(world) is None
    assert "Aucun plan précédent" in facts_text(INPUT)
    assert "Bilan du plan précédent" not in facts_text(INPUT)


def test_a_frozen_bilan_is_read_as_it_was() -> None:
    world, _ = ended_world()
    for rid in ("r1", "r2", "free"):
        give(world, rid)
    frozen = bilan(world)
    assert previous(world) == frozen


def test_a_closed_plan_not_yet_opened_is_computed_not_frozen() -> None:
    world, _ = ended_world()
    for rid in ("r1", "r2", "free"):
        give(world, rid)
    computed = previous(world)
    assert computed is not None and computed.ended == "finished"
    assert computed.ctl_start is None  # decision facts only (NFR10)
    assert world.m.reviews == {}


def test_a_missing_ressenti_makes_the_generation_wait() -> None:
    world, _ = ended_world()
    give(world, "r1")
    with pytest.raises(ReviewError) as refused:
        previous(world)
    assert refused.value.code == "FEELING_REQUIRED"


def test_an_active_plan_gives_a_provisional_bilan_at_today() -> None:
    world, _ = active_world()
    world.facts.received = []
    ordered = sorted(world.m.workouts.values(), key=lambda w: w.day)
    run_on(world, "r1", ordered[0])
    at(world, ordered[1].day, 8)
    attach(world)
    give(world, "r1", Feeling.EASY)
    r = previous(world)
    assert r is not None and r.ended == "active"
    assert r.last_day == ordered[1].day
    assert r.sessions_done == 1
    assert r.sessions_planned == sum(1 for w in ordered if w.day <= ordered[1].day)
    assert world.m.reviews == {}  # never saved


PREVIOUS = PreviousPlan(
    first_day=date(2026, 10, 5),
    last_day=date(2026, 12, 13),
    provisional=False,
    goal_distance_m=10000,
    goal_time_s=47 * 60,
    chrono_s=46 * 60 + 30,
    done_m=312000,
    planned_m=340000,
    sessions_done=38,
    sessions_planned=42,
    compliance_pct=81,
    feelings=(("easy", 20), ("hard", 4), ("normal", 14)),
    ctl=(31.0, 38.0),
)


def test_the_llm_is_given_the_bilan_to_cite_in_one_line() -> None:
    text = facts_text(replace(INPUT, previous=PREVIOUS))
    assert "Bilan du plan précédent (figé), du 2026-10-05 au 2026-12-13" in text
    assert "46 min 30 pour 47 min 00 visé" in text
    assert "38 réalisées sur 42" in text
    assert "81 %" in text
    assert "20 facile, 4 dur, 14 normal" in text
    assert "pour contexte seulement" in text
    assert "cite ce Bilan en une ligne" in text
    assert "Aucun plan précédent" not in text
