"""Story 7.8: the Mode Reprise ends by itself, then new paces are proposed once."""

from dataclasses import replace
from datetime import timedelta

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_attachment_answer import active
from unit.test_api_epic3 import TODAY

from running.application.ports.facts import BestEffort
from running.application.recovery_exit import review
from running.domain.pace_threshold import Origin, ThresholdStatus, in_force
from running.domain.plan import PlanStatus
from running.domain.recovery import Marks


def in_reprise(api, ends_in: int) -> None:
    """The active Plan in Mode Reprise, its end `ends_in` days from today."""
    (plan,) = [
        p for _, p in api.store.memory.plans.values() if p.status is PlanStatus.ACTIVE
    ]
    started = TODAY + timedelta(ends_in) - timedelta(14)
    marks = Marks(
        started, started - timedelta(40), started - timedelta(50), 40000, 14000
    )
    api.store.memory.plans[plan.id] = (ATHLETE_ID, replace(plan, recovery=marks))


def plan_of(api):
    (plan,) = [
        p for _, p in api.store.memory.plans.values() if p.status is PlanStatus.ACTIVE
    ]
    return plan


def efforts_since_the_comeback(api, ten_k_s: int = 2400) -> None:
    day = TODAY - timedelta(5)
    api.facts.efforts = [
        BestEffort("b1", TODAY - timedelta(200), 5000, 1000, "real"),  # before
        BestEffort("r1", day, 5000, ten_k_s * 1000 // 2080, "real"),
        BestEffort("r2", day, 10000, ten_k_s, "real"),
    ]


def test_not_yet_its_end_the_mode_goes_on() -> None:
    api = active()
    in_reprise(api, ends_in=1)
    assert review(api.store, api.facts, FixedClock(), ATHLETE_ID) is False
    assert plan_of(api).recovery is not None


def test_at_its_end_the_mode_ends_silently_and_new_paces_are_proposed() -> None:
    api = active()
    in_reprise(api, ends_in=0)
    efforts_since_the_comeback(api)
    assert review(api.store, api.facts, FixedClock(), ATHLETE_ID) is True
    assert plan_of(api).recovery is None
    (proposal,) = api.http.get("/pending-actions").json()["proposals"]
    assert proposal["kind"] == "pace_threshold" and proposal["expires_on"] is None
    assert proposal["threshold_from_s_per_km"] == 265
    assert proposal["threshold_to_s_per_km"] < 265  # faster since the comeback
    assert "Fin du Mode Reprise" in proposal["why"]
    with api.store.transaction() as tx:
        estimated = [
            v
            for v in tx.thresholds(ATHLETE_ID)
            if v.status is ThresholdStatus.ESTIMATED
        ]
    assert [v.origin for v in estimated] == [Origin.PERIODIC]
    # only once: the mode is over
    assert review(api.store, api.facts, FixedClock(), ATHLETE_ID) is False

    sent = len(api.store.memory.outbox)
    confirmed = api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    assert confirmed.status_code == 204, confirmed.json()
    with api.store.transaction() as tx:
        now = in_force(tx.thresholds(ATHLETE_ID), TODAY)
    assert now is not None and now.s_per_km == proposal["threshold_to_s_per_km"]
    upserts = api.store.memory.outbox[sent:]
    assert upserts and {o["operation"] for o in upserts} == {"upsert"}


def test_refused_the_threshold_in_force_stays() -> None:
    api = active()
    in_reprise(api, ends_in=0)
    efforts_since_the_comeback(api)
    review(api.store, api.facts, FixedClock(), ATHLETE_ID)
    (proposal,) = api.http.get("/pending-actions").json()["proposals"]
    api.http.post(f"/proposals/{proposal['id']}/refusal")
    with api.store.transaction() as tx:
        versions = tx.thresholds(ATHLETE_ID)
    assert in_force(versions, TODAY).s_per_km == 265
    assert ThresholdStatus.ESTIMATED not in {v.status for v in versions}


def test_too_few_efforts_since_the_comeback_the_threshold_stays() -> None:
    api = active()
    in_reprise(api, ends_in=0)
    api.facts.efforts = [BestEffort("b1", TODAY - timedelta(200), 5000, 1000, "real")]
    assert review(api.store, api.facts, FixedClock(), ATHLETE_ID) is True
    assert api.http.get("/pending-actions").json()["proposals"] == []


def test_a_small_gap_proposes_nothing() -> None:
    api = active()
    in_reprise(api, ends_in=0)
    efforts_since_the_comeback(api)
    with api.store.transaction() as tx:
        from running.application.new_paces import propose

        assert not propose(tx, FixedClock(), ATHLETE_ID, 264, "x", Origin.PERIODIC)
