"""Story 6.2: change a Séance's type, volume or intensity by hand (FR22, SM-C1)."""

from dataclasses import replace

from support.fake_athletes import ATHLETE_ID
from unit.test_api_attachment_answer import TUESDAY, active, first_workout

from running.application.plans import _settings
from running.domain.intensity import IntensityRef
from running.domain.session import (
    PURPOSES,
    DraftBlock,
    DraftStep,
    SessionType,
    Volume,
    VolumeUnit,
    resolve,
)
from running.domain.workout import StepKind

S = VolumeUnit.SECONDS


def edit(kind: str, ref: str, amount: int, unit: str = "m") -> dict:
    return {"kind": kind, "ref": ref, "volume_amount": amount, "volume_unit": unit}


def test_intensities_are_a_named_list_with_their_target() -> None:
    api = active()
    w = first_workout(api)
    body = api.http.get(f"/workouts/{w.id}/edit-options").json()
    assert (body["kind"], body["ref"]) == ("easy", w.ref.value)
    kinds = {k["kind"]: k["refs"] for k in body["kinds"]}
    assert "race" not in kinds
    threshold = {r["ref"]: r["target"] for r in kinds["threshold"]}
    assert set(threshold) == {"T", "Z4"}
    assert threshold["T"]["pace"]["display_s_per_km"] > 0
    assert threshold["Z4"]["pace"] or threshold["Z4"]["hr_last_zone"] == 4


def test_a_rise_over_the_cap_is_refused_live_with_the_gap() -> None:
    api = active()
    w = first_workout(api)
    preview = api.http.post(
        f"/workouts/{w.id}/edit-preview", json=edit("easy", "Z2", 16000)
    ).json()
    assert preview["judged"]["blocking"] and "16 km" in preview["judged"]["blocking"][0]
    refused = api.http.post(f"/workouts/{w.id}/edit", json=edit("easy", "Z2", 16000))
    assert (refused.status_code, refused.json()["code"]) == (409, "EDIT_REFUSED")
    assert api.store.memory.workouts[w.id].distance_m == w.distance_m


def test_a_lower_distance_is_never_refused() -> None:
    api = active()
    w = first_workout(api)
    memory = api.store.memory
    memory.workouts[w.id] = replace(memory.workouts[w.id], distance_m=20000)
    saved = api.http.post(f"/workouts/{w.id}/edit", json=edit("easy", "Z2", 15000))
    assert saved.status_code == 200, saved.json()
    assert saved.json()["judged"]["blocking"] == []
    assert memory.workouts[w.id].distance_m == 15000


def test_a_new_type_rebuilds_the_blocs_and_the_purpose_follows() -> None:
    api = active()
    w = first_workout(api)
    sent = api.jobs.publications
    saved = api.http.post(
        f"/workouts/{w.id}/edit", json=edit("interval", "I", 5000)
    ).json()
    workout = saved["workout"]
    assert workout["kind"] == "interval"
    assert workout["name"] == "Fractionné 5 × 1 km"
    assert workout["purpose"] == PURPOSES[SessionType.INTERVAL]
    assert workout["justification"] is None
    assert [b["repeat"] for b in workout["blocks"]] == [None, 5, None]
    stored = api.store.memory.workouts[w.id]
    assert stored.snapshot["athlete_edits"] == 1  # apart from the Ajustements
    assert stored.format.value == "classic"  # built by the code: no format
    assert api.store.memory.outbox[-1]["operation"] == "upsert"
    assert api.jobs.publications == sent + 1


def test_a_free_value_or_a_wrong_intensity_is_refused() -> None:
    api = active()
    w = first_workout(api)
    for body in (edit("easy", "T", 8000), edit("easy", "fast", 8000)):
        refused = api.http.post(f"/workouts/{w.id}/edit", json=body)
        assert (refused.status_code, refused.json()["code"]) == (422, "EDIT_INVALID")
    race = api.http.post(f"/workouts/{w.id}/edit", json=edit("race", "GOAL", 10000))
    assert race.json()["code"] == "EDIT_INVALID"


def test_only_a_weekly_volume_crossed_warns_and_saves() -> None:
    api = active()
    memory = api.store.memory
    tuesday = first_workout(api)
    # 13 km is within 115 % of the 12 km reference; the week goes over its cap.
    preview = api.http.post(
        f"/workouts/{tuesday.id}/edit-preview", json=edit("easy", "Z2", 13000)
    ).json()
    assert preview["judged"]["blocking"] == []
    assert any("Semaine du" in m for m in preview["judged"]["warnings"])
    saved = api.http.post(
        f"/workouts/{tuesday.id}/edit", json=edit("easy", "Z2", 13000)
    )
    assert saved.status_code == 200
    assert memory.workouts[tuesday.id].day == TUESDAY


def test_without_the_ai_the_same_type_keeps_the_structure_the_ai_wrote() -> None:
    """Badr, 2026-12-31: by hand, a shorter fractionné drops repetitions; the warm-up
    and the cool-down the AI chose stay."""
    api = active()
    w = first_workout(api)
    memory = api.store.memory
    six = (
        DraftBlock(1, (DraftStep(StepKind.WARMUP, IntensityRef.Z2, 1200, S),)),
        DraftBlock(
            6,
            (
                DraftStep(StepKind.ACTIVE, IntensityRef.I, 800, VolumeUnit.METRES),
                DraftStep(StepKind.RECOVERY, IntensityRef.Z1, 120, S),
            ),
        ),
        DraftBlock(1, (DraftStep(StepKind.COOLDOWN, IntensityRef.Z1, 720, S),)),
    )
    with api.store.transaction() as tx:
        plan = tx.plan(w.plan_id)
        assert plan is not None
        settings = _settings(tx, ATHLETE_ID, plan)
    blocks = resolve(SessionType.INTERVAL, six, settings)
    memory.workouts[w.id] = replace(
        memory.workouts[w.id],
        kind=SessionType.INTERVAL,
        ref=IntensityRef.I,
        volume=Volume(4800, VolumeUnit.METRES),
        blocks=blocks,
        snapshot={**memory.workouts[w.id].snapshot, "format": "short_intervals"},
    )
    saved = api.http.post(f"/workouts/{w.id}/edit", json=edit("interval", "I", 3200))
    assert saved.status_code == 200, saved.json()
    # The format the AI chose stays with its structure (Badr, 2027-01-01).
    assert saved.json()["workout"]["name"] == "VMA courte 4 × 800 m"
    assert memory.workouts[w.id].format.value == "short_intervals"
    after = memory.workouts[w.id].blocks
    assert after[0] == blocks[0] and after[2] == blocks[2]
