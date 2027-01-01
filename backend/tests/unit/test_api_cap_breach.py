"""Story 6.6: one proposal brings back to the cap the Séances grown too long, never
the Épreuve, without a regeneration (FR18, FR19)."""

from dataclasses import replace
from datetime import date, timedelta
from uuid import UUID

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_attachment_answer import TUESDAY, active, first_workout
from unit.test_api_sick import ran_before

from running.application import adjust, cap_breach, cap_warning
from running.application.parameters import set_run_cap
from running.application.plans import _settings
from running.domain.intensity import IntensityRef
from running.domain.plan import WorkoutStatus
from running.domain.proposal import ProposalStatus
from running.domain.session import (
    SessionType,
    Volume,
    VolumeUnit,
    build,
    planned_distance_m,
)


def longer(api, w, metres: int) -> None:
    memory = api.store.memory
    memory.workouts[w.id] = replace(
        memory.workouts[w.id],
        distance_m=metres,
        volume=Volume(metres, VolumeUnit.METRES),
    )


def on(api, day: date):
    return next(w for w in api.store.memory.workouts.values() if w.day == day)


def review(api) -> bool:
    return cap_breach.review(api.store, api.facts, FixedClock(), ATHLETE_ID)


def breached():
    """Tuesday's footing at 15 km, its cap 13,2 km (12 km run on the 27th)."""
    api = active()
    ran_before(api)
    longer(api, first_workout(api), 15000)
    return api


def pending(api) -> list[dict]:
    return api.http.get("/pending-actions").json()["proposals"]


def test_after_a_sync_one_proposal_brings_every_seance_back_to_the_cap() -> None:
    api = breached()
    race = on(api, TUESDAY + timedelta(days=2))
    api.store.memory.workouts[race.id] = replace(
        race, kind=SessionType.RACE, distance_m=20000
    )
    assert review(api) is True
    assert review(api) is False  # one at a time
    (proposal,) = pending(api)
    assert proposal["kind"] == "cap_breach"
    assert proposal["subject"] == "Plafond dépassé"
    (change,) = proposal["changes"]  # never the Épreuve
    assert change["workout_id"] == str(first_workout(api).id)
    assert change["after_distance_m"] <= 13800
    assert proposal["expires_on"] is None  # it does not end at midnight


def test_confirm_reduces_and_republishes_without_a_regeneration() -> None:
    api = breached()
    review(api)
    (proposal,) = pending(api)
    generations = len(api.jobs.generations)
    confirmed = api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    assert confirmed.status_code == 204
    w = api.store.memory.workouts[first_workout(api).id]
    assert w.distance_m <= 13800 and w.kind is SessionType.EASY
    assert api.store.memory.outbox[-1]["operation"] == "upsert"
    assert len(api.jobs.generations) == generations
    detail = api.http.get(f"/workouts/{w.id}").json()
    assert detail["cap_warning"] is None


def test_refused_the_seances_keep_their_warning_and_it_never_comes_back() -> None:
    api = breached()
    review(api)
    (proposal,) = pending(api)
    assert api.http.post(f"/proposals/{proposal['id']}/refusal").status_code == 204
    w = first_workout(api)
    assert api.http.get(f"/workouts/{w.id}").json()["cap_warning"]
    assert api.store.memory.workouts[w.id].distance_m == 15000
    assert review(api) is False
    assert pending(api) == []


def test_once_the_cap_holds_again_it_is_no_longer_to_confirm() -> None:
    api = breached()
    review(api)
    (proposal,) = pending(api)
    longer(api, first_workout(api), 8000)
    assert pending(api) == []
    stale = api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    assert stale.json()["code"] == "PROPOSAL_STALE"
    stored = api.store.memory.proposals[UUID(proposal["id"])][1]
    assert stored.status is ProposalStatus.OBSOLETE


def test_left_waiting_it_does_not_expire_at_midnight() -> None:
    api = breached()
    review(api)
    (proposal,) = pending(api)
    p = api.store.memory.proposals[UUID(proposal["id"])][1]
    api.store.memory.proposals[p.id] = (
        ATHLETE_ID,
        replace(p, proposed_on=p.proposed_on - timedelta(days=3)),
    )
    assert [x["id"] for x in pending(api)] == [proposal["id"]]


def test_an_impediment_that_causes_a_passing_carries_its_reductions() -> None:
    api = active()
    ran_before(api)
    memory = api.store.memory
    jan10, jan17 = date(2027, 1, 10), date(2027, 1, 17)
    longer(api, on(api, jan10), 13000)  # 115 % of 12 km at most: fits
    longer(api, on(api, jan17), 14300)  # 115 % of 13 km: fits while it is there
    for w in list(memory.workouts.values()):
        if w.day < jan10:
            memory.workouts[w.id] = replace(w, status=WorkoutStatus.CANCELLED)
    proposal = api.http.post("/last-minute", json={"choice": "cancel"}).json()
    days = {c["day"]: c for c in proposal["changes"]}
    assert days[jan10.isoformat()]["after_day"] is None
    assert days[jan17.isoformat()]["after_distance_m"] <= 13800
    assert review(api) is False or pending(api)[0]["kind"] == "disruption"


def test_a_fast_seance_is_shortened_only_as_much_as_the_cap_asks() -> None:
    api = active()
    w = first_workout(api)
    with api.store.transaction() as tx:
        plan = tx.plan(w.plan_id)
        assert plan is not None
        settings = _settings(tx, ATHLETE_ID, plan)

        def total(metres: int) -> int:
            volume = Volume(metres, VolumeUnit.METRES)
            return planned_distance_m(
                build(SessionType.THRESHOLD, volume, IntensityRef.T, settings), settings
            )

        fast = replace(
            w,
            kind=SessionType.THRESHOLD,
            ref=IntensityRef.T,
            volume=Volume(8000, VolumeUnit.METRES),
            blocks=build(
                SessionType.THRESHOLD,
                Volume(8000, VolumeUnit.METRES),
                IntensityRef.T,
                settings,
            ),
            distance_m=total(8000),
        )
        cap = total(8000) * 3 // 4
        smaller = adjust.shrunk(tx, ATHLETE_ID, fast, cap)
    ratio = 8000 * cap // fast.distance_m // 100 * 100
    assert smaller.distance_m <= cap
    # The first 100 m step under the cap, from the ratio down: no second ratio.
    fits = next(m for m in range(ratio, 0, -100) if total(m) <= cap)
    assert smaller.volume.amount == fits


def test_the_warning_reads_the_cap_pinned_by_the_plan() -> None:
    """A cap changed in the settings serves the next Plan only (AD-11)."""
    api = breached()
    before = cap_warning.plan_cap_warnings(
        api.store, api.facts, FixedClock(), ATHLETE_ID
    )
    set_run_cap(api.store, FixedClock(), ATHLETE_ID, 130)
    assert before
    assert before == cap_warning.plan_cap_warnings(
        api.store, api.facts, FixedClock(), ATHLETE_ID
    )
