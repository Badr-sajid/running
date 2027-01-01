"""« Demander un changement à l'IA » (story 6.7, FR22): one sentence, one week.

The LLM only proposes changes to existing Séances of one week: their type and their
whole structure in Blocs, in references, never a resolved value. The code checks
each Bloc, resolves it, and runs the same guards as « Modifier à la main »: what
would be refused by hand is refused here (AD-12). A request out of scope (several
weeks, an added or removed Séance, the Objectif, an ambiguous sentence) changes
nothing and costs no attempt. The proposal expires at the end of the day; a Séance
changed meanwhile makes the request one to redo (AD-4).
"""

import json
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from typing import Any
from uuid import UUID

from running.application import edit_workout
from running.application.calendar_day import today
from running.application.plan_generation import KINDS_TEXT, CallLog, call_log
from running.application.plans import (
    MAX_INSTRUCTION_LENGTH,
    PlanError,
    _done,
    _races_run,
    _settings,
    cancellable,
)
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.jobs import Jobs
from running.application.ports.llm import Llm, LlmRequest, LlmUnavailable
from running.application.ports.store import Store, Tx
from running.application.proposals import Handler, replace_open
from running.domain.guards import Guard, PlannedSession, check, monday
from running.domain.intensity import IntensityRef
from running.domain.llm_output import (
    BLOCKS_SCHEMA,
    FORMAT_SCHEMA,
    blocks_json,
    parse_blocks,
)
from running.domain.plan import LlmCallRecord, PlanStatus, StoredWorkout, WorkoutStatus
from running.domain.proposal import (
    Change,
    Effect,
    Proposal,
    ProposalKind,
    ProposalStatus,
)
from running.domain.recovery import unreferenced
from running.domain.session import (
    PURPOSES,
    DraftBlock,
    InvalidSkeleton,
    SessionFormat,
    SessionType,
    Volume,
    VolumeUnit,
    check_format,
    check_structure,
    drafts_of,
    main_ref,
    main_volume,
    planned_distance_m,
    planned_duration_s,
    resolve,
    standard,
    title,
)

KIND = "ai_edit"
SCOPES = ("ok", "multiple_weeks", "add", "remove", "goal", "ambiguous")
DAY_NAMES = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")

SYSTEM = (
    "Tu es l'assistant d'un coureur. Il demande en une phrase un changement de son "
    "plan d'entraînement. Tu ne changes qu'une seule semaine, et seulement les "
    "séances qui y existent déjà : leur type et leur structure en blocs "
    "(échauffement, travail, récupérations, retour au calme, répétitions), chaque "
    "bloc avec sa référence d'intensité, jamais une allure. Tu "
    "n'ajoutes ni ne supprimes de séance, tu ne changes pas l'objectif. Si la "
    "demande sort de ce cadre ou est ambiguë, dis-le avec le champ scope, sans rien "
    "proposer. Une baisse est toujours possible ; une hausse doit rester sous le "
    "plafond de {run_cap_pct} % de la plus longue course des 30 jours d'avant. "
    "Réponds en JSON selon le schéma, en français, tutoiement."
)


def system(run_cap_pct: int) -> str:
    """The instructions, with the per-run cap in force (a parameter, AD-11)."""
    return SYSTEM.format(run_cap_pct=run_cap_pct)


SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["scope", "week", "why", "sessions"],
    "properties": {
        "scope": {"type": "string", "enum": list(SCOPES)},
        "week": {"type": ["integer", "null"]},
        "why": {"type": "string"},
        "sessions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["date", "type", "format", "blocks"],
                "properties": {
                    "date": {"type": "string"},
                    "type": {"type": "string"},
                    "format": FORMAT_SCHEMA,
                    "blocks": BLOCKS_SCHEMA,
                },
            },
        },
    },
}


def fingerprint(w: StoredWorkout) -> str:
    """What the request was made on: any change since makes it one to redo."""
    return "|".join(
        [
            w.day.isoformat(),
            w.status.value,
            w.kind.value,
            w.format.value,
            w.ref.value,
            f"{w.volume.amount}{w.volume.unit.value}",
            json.dumps(blocks_json(drafts_of(w.blocks)), sort_keys=True),
        ]
    )


@dataclass(frozen=True)
class Week:
    number: int  # 1 for the Plan's first week
    monday: date
    seances: list[StoredWorkout]  # editable ones only


@dataclass(frozen=True)
class Scene:
    plan_id: UUID
    plan_version: int
    today: date
    weeks: list[Week]
    workouts: list[StoredWorkout]


def _scene(tx: Tx, clock: Clock, athlete_id: UUID) -> Scene:
    active = tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
    if not active:
        raise PlanError("NO_ACTIVE_PLAN", "Aucun Plan en cours.")
    plan = active[0]
    workouts = tx.workouts(plan.id)
    day = today(tx, clock, athlete_id)
    first = monday(min(w.day for w in workouts))
    weeks: dict[int, Week] = {}
    for w in sorted(workouts, key=lambda w: w.day):
        n = (monday(w.day) - first).days // 7 + 1
        week = weeks.setdefault(n, Week(n, monday(w.day), []))
        if w.kind is not SessionType.RACE and cancellable(tx, clock, athlete_id, w):
            week.seances.append(w)
    return Scene(plan.id, plan.version, day, list(weeks.values()), workouts)


def prompt_text(scene: Scene, instruction: str, errors: list[str]) -> str:
    lines = [f"Aujourd'hui : {scene.today.isoformat()}.", "", "Séances modifiables :"]
    for week in scene.weeks:
        if not week.seances:
            continue
        lines.append(f"Semaine {week.number} (du {week.monday.isoformat()}) :")
        for w in week.seances:
            blocks = json.dumps(blocks_json(drafts_of(w.blocks)), ensure_ascii=False)
            lines.append(
                f"- {w.day.isoformat()} ({DAY_NAMES[w.day.weekday()]}) : type "
                f"{w.kind.value}, format {w.format.value}, blocs {blocks}."
            )
    lines += [
        "",
        KINDS_TEXT,
        "Les blocs ont la même forme que ci-dessus : « repeat » et ses étapes "
        '(kind, intensity_ref, amount, unit "m" ou "s").',
        "Pour chaque séance changée, donne-la entière (date, type, format, tous "
        "ses blocs) ; n'inclus pas celles qui ne changent pas. « why » explique le "
        "changement en une ou deux phrases, sans chiffre inventé.",
        "",
        f"Demande du coureur : {instruction}",
    ]
    if errors:
        lines += ["", "Ta réponse précédente a été refusée :", *errors]
    return "\n".join(lines)


@dataclass(frozen=True)
class Edit:
    workout: StoredWorkout
    kind: SessionType
    drafts: tuple[DraftBlock, ...]
    format: SessionFormat = SessionFormat.CLASSIC


def _parse(scene: Scene, raw: dict[str, Any]) -> tuple[Week, list[Edit]]:
    """The checks of the code: one week, its Séances only, valid references."""
    week = next((w for w in scene.weeks if w.number == raw.get("week")), None)
    if week is None or not week.seances:
        raise ValueError("Cette semaine n'a aucune séance modifiable.")
    by_day = {w.day.isoformat(): w for w in week.seances}
    edits = []
    for s in raw["sessions"]:
        w = by_day.get(s["date"])
        if w is None:
            raise ValueError(f"{s['date']} : pas une séance modifiable de la semaine.")
        try:
            kind = SessionType(s["type"])
            fmt = SessionFormat(s["format"])
            drafts = parse_blocks(s["blocks"])
        except (ValueError, KeyError, TypeError) as bad:
            raise ValueError(f"{s['date']} : valeur inconnue ({bad}).") from bad
        try:
            check_format(kind, fmt)
            check_structure(kind, drafts)
        except InvalidSkeleton as bad:
            raise ValueError(f"{s['date']} : {bad}.") from bad
        edits.append(Edit(w, kind, drafts, fmt))
    if not edits or len({e.workout.id for e in edits}) != len(edits):
        raise ValueError("Aucune séance changée, ou une séance deux fois.")
    return week, edits


def _rebuilt(tx: Tx, athlete_id: UUID, e: Edit) -> StoredWorkout:
    plan = tx.plan(e.workout.plan_id)
    assert plan is not None
    settings = _settings(tx, athlete_id, plan)
    blocks = resolve(e.kind, e.drafts, settings)
    volume = main_volume(e.kind, blocks, settings)
    w = e.workout
    kind_changed = e.kind is not w.kind
    return replace(
        w,
        kind=e.kind,
        ref=main_ref(e.kind, blocks),
        volume=volume,
        blocks=blocks,
        distance_m=planned_distance_m(blocks, settings),
        duration_s=planned_duration_s(blocks, settings),
        purpose=PURPOSES[e.kind] if kind_changed else w.purpose,
        justification=None if kind_changed else w.justification,
        snapshot={
            **w.snapshot,
            "name": title(e.kind, volume, blocks, e.format),
            "format": e.format.value,
            "adjusted": KIND,
        },
    )


def _blocking(
    tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID, after: list
) -> tuple[str, list[str]] | None:
    """The same rules as by hand (AD-12), with the code the screen names: a Séance
    lightened less than 7 days ago made heavier, race pace before the end of the
    Mode Reprise, a new per-run cap crossed by a rise."""
    scene_today = today(tx, clock, athlete_id)
    done = _done(facts, scene_today, _races_run(tx, athlete_id))
    first = after[0][0]
    c, _ = edit_workout._context(tx, clock, athlete_id, first.id)
    of = [(replace(c, workout=old), new) for old, new in after]
    if heavy := [m for one, new in of for m in edit_workout.too_heavy(one, new)]:
        return "GUARD_LIGHTENED", heavy
    if early := [
        m for one, new in of for m in edit_workout.race_pace_too_early(one, new)
    ]:
        return "GUARD_RECOVERY", early
    changed = {old.id: new for old, new in after}

    def sessions(use_new: bool) -> list[PlannedSession]:
        out = []
        for w in c.workouts:
            if use_new and w.id in changed:
                w = changed[w.id]
            if w.status is WorkoutStatus.PLANNED and w.day >= c.today:
                out.append(PlannedSession(w.day, w.kind, w.distance_m, w.duration_s))
        return out

    def key(v):
        return (v.guard, v.day)

    before = {key(v) for v in check(done, sessions(False), c.prefs, c.p, c.race_day)}
    risen = {new.day for old, new in after if new.distance_m > old.distance_m}
    capped = [
        v.message
        for v in check(done, sessions(True), c.prefs, c.p, c.race_day)
        if v.guard is Guard.RUN_CAP
        and key(v) not in before
        and v.day in risen
        and not (c.recovery_end is not None and unreferenced(v))
    ]
    return ("GUARD_RUN_CAP", capped) if capped else None


def request_ai_edit(
    store: Store, jobs: Jobs, clock: Clock, athlete_id: UUID, instruction: str
) -> int:
    """« Je regarde ta semaine… »: the cycle runs on the interactive queue."""
    text = instruction.strip()
    if not text:
        raise PlanError("INSTRUCTION_EMPTY", "Écris ce que tu veux changer.")
    if len(text) > MAX_INSTRUCTION_LENGTH:
        raise PlanError("INSTRUCTION_TOO_LONG", "Ta demande est trop longue.")
    with store.transaction() as tx:
        _scene(tx, clock, athlete_id)
    return jobs.enqueue_ai_edit(athlete_id, text)


def run_ai_edit(
    store: Store,
    facts: DecisionFacts,
    llm: Llm,
    clock: Clock,
    athlete_id: UUID,
    instruction: str,
    job_id: int | None = None,
    monotonic: Callable[[], float] = time.monotonic,
) -> str:
    """The job: the proposal's id, or the code of why there is none. Never writes
    a Séance: only a proposal, to confirm."""

    def end(code: str | None, step: str | None = None) -> str:
        if job_id is not None:
            with store.transaction() as tx:
                tx.save_progress(
                    job_id, athlete_id, KIND, 1, 1, step, code, clock.now()
                )
        return code or step or ""

    with store.transaction() as tx:
        scene = _scene(tx, clock, athlete_id)
        p = tx.parameters(
            next(
                x for x in tx.plans(athlete_id, frozenset({PlanStatus.ACTIVE}))
            ).parameter_set_id
        )
        assert p is not None

    def log(call: CallLog) -> None:
        with store.transaction() as tx:
            tx.add_llm_call(
                athlete_id,
                LlmCallRecord(
                    usage=call.usage,
                    model=call.model,
                    effort=call.effort,
                    attempt=call.attempt,
                    input_tokens=call.input_tokens,
                    output_tokens=call.output_tokens,
                    cost_eur=round(call.cost_eur, 4),
                    duration_s=round(call.duration_s, 1),
                    outcome=call.outcome,
                    job_id=job_id,
                    created_at=clock.now(),
                ),
            )

    start = monotonic()
    errors: list[str] = []
    guard_failed: str | None = None
    attempt = 0
    while attempt < p.llm_attempts:
        remaining = p.llm_edit_cycle_s - (monotonic() - start)
        if remaining <= 0:
            return end("TIMEOUT")
        attempt += 1
        request = LlmRequest(
            usage=KIND,
            model=p.llm_edit_model,
            effort=p.llm_edit_effort,
            system=system(p.run_cap_pct),
            prompt=prompt_text(scene, instruction, errors),
            schema=SCHEMA,
            timeout_s=remaining,
        )
        try:
            reply = llm.complete(request)
        except LlmUnavailable as error:
            log(call_log(request, attempt, None, error.code, p.eur_per_usd))
            return end("LLM_UNAVAILABLE")
        try:
            raw = json.loads(reply.text or "")
            scope = raw["scope"]
        except ValueError, KeyError, TypeError:
            log(call_log(request, attempt, reply, "BAD_JSON", p.eur_per_usd))
            errors = ["Réponse illisible : respecte le schéma JSON."]
            continue
        if scope != "ok":
            # Out of scope: nothing changes, and no attempt is counted.
            log(call_log(request, attempt, reply, f"SCOPE_{scope}", p.eur_per_usd))
            return end(f"SCOPE_{str(scope).upper()}")
        with store.transaction() as tx:
            try:
                week, edits = _parse(scene, raw)
                after = [(e.workout, _rebuilt(tx, athlete_id, e)) for e in edits]
            except (ValueError, InvalidSkeleton) as bad:
                log(call_log(request, attempt, reply, "REJECTED", p.eur_per_usd))
                errors = [str(bad)]
                continue
            except KeyError, TypeError, AttributeError:
                # Valid JSON of another shape: one attempt, never a crash (AD-7).
                log(call_log(request, attempt, reply, "REJECTED", p.eur_per_usd))
                errors = ["Réponse incomplète : respecte le schéma JSON."]
                continue
            blocking = _blocking(tx, facts, clock, athlete_id, after)
            if blocking:
                log(call_log(request, attempt, reply, "GUARD", p.eur_per_usd))
                guard_failed, messages = blocking
                errors = [f"Garde-fou franchi : {m}" for m in messages]
                continue
            log(call_log(request, attempt, reply, "ok", p.eur_per_usd))
            proposal = Proposal(
                id=uuid.uuid7(),
                kind=ProposalKind.AI_EDIT,
                status=ProposalStatus.OPEN,
                plan_id=scene.plan_id,
                payload={
                    "instruction": instruction,
                    "week": week.number,
                    "why": str(raw.get("why", ""))[:600],
                    "edits": [
                        {
                            "workout_id": str(e.workout.id),
                            "kind": e.kind.value,
                            "format": e.format.value,
                            "blocks": blocks_json(e.drafts),
                            "fingerprint": fingerprint(e.workout),
                        }
                        for e in edits
                    ],
                },
                proposed_on=scene.today,
                created_at=clock.now(),
                base_plan_version=scene.plan_version,
                # Shown by the waiting sheet; closed, it waits on the Accueil.
                dismissed_at=clock.now(),
            )
            replace_open(tx, athlete_id, proposal)
        return end(None, f"proposal:{proposal.id}")
    return end(guard_failed or "REJECTED")


def _edits(tx: Tx, clock: Clock, athlete_id: UUID, p: Proposal) -> list[Edit] | None:
    out = []
    for raw in p.payload["edits"]:
        w = tx.workout(UUID(raw["workout_id"]))
        if (
            w is None
            or fingerprint(w) != raw["fingerprint"]
            or not cancellable(tx, clock, athlete_id, w)
        ):
            return None  # changed since: the request is to redo
        kind = SessionType(raw["kind"])
        if "blocks" in raw:
            drafts = parse_blocks(raw["blocks"])
        else:  # a proposal made before the LLM wrote the Blocs (2026-12-31)
            volume = Volume(raw["amount"], VolumeUnit(raw["unit"]))
            drafts = standard(kind, volume, IntensityRef(raw["ref"]))
        fmt = SessionFormat(raw.get("format", "classic"))
        out.append(Edit(w, kind, drafts, fmt))
    return out


def compute(
    tx: Tx, facts: DecisionFacts, clock: Clock, athlete_id: UUID, p: Proposal
) -> Effect | None:
    edits = _edits(tx, clock, athlete_id, p)
    if edits is None:
        return None
    changes = []
    for e in edits:
        new = _rebuilt(tx, athlete_id, e)
        changes.append(
            Change(
                e.workout.id,
                str(e.workout.snapshot.get("name", "")),
                e.workout.day,
                e.workout.distance_m,
                after_name=str(new.snapshot.get("name", "")),
                after_day=new.day,
                after_distance_m=new.distance_m,
                after_kind=new.kind.value,
            )
        )
    return Effect(
        subject=f"Ta demande pour la semaine {p.payload['week']}",
        why=p.payload["why"] or p.payload["instruction"],
        changes=tuple(changes),
    )


def apply(tx: Tx, clock: Clock, athlete_id: UUID, p: Proposal, effect: Effect) -> None:
    edits = _edits(tx, clock, athlete_id, p)
    assert edits is not None
    now = clock.now()
    for e in edits:
        new = _rebuilt(tx, athlete_id, e)
        tx.save_workouts(new.plan_id, [new])
        tx.enqueue_publication(athlete_id, new.id, "upsert", now)


HANDLER = Handler(compute=compute, apply=apply)
