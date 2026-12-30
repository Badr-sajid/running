"""Replay of story 4.13 (AR49, AR66): the app's Feedback on about ten real runs.

Same Conformité and same Feedback cycle as the app (domain and application code),
on runs read from intervals.icu (read only), with the planned Séance typed again in
a JSON file and a Ressenti given from memory. Nothing is written to the app: no
Ressenti, no Feedback, no run. The report is written outside the repository, for
Badr to grade each avis (justesse, utilité, répétition, chiffres).

    set -a; . ./.env; set +a
    uv run python tools/replay_feedback.py --plan /opt/running/replay/plan.json \\
        --out /opt/running/replay/report.md

plan.json (never in the repository), oldest run first or not, it is sorted:

    [{"activity": "i123", "day": "2026-10-04", "feeling": "normal",
      "kind": "interval", "name": "Fractionné 6 × 800 m", "purpose": "VMA",
      "blocks": [
        {"kind": "warmup", "duration_s": 900, "hr": [0, 140]},
        {"repeat": 6, "steps": [
          {"kind": "active", "distance_m": 800, "pace": [225, 235]},
          {"kind": "recovery", "duration_s": 120, "hr": [0, 140]}]},
        {"kind": "cooldown", "duration_s": 600, "hr": [0, 140]}],
      "role": {"week": 3, "weeks": 10, "goal_distance_m": 10000,
               "goal_time_s": 2700, "days_to_goal": 50, "next_name": "Sortie longue"}}]

"role" is optional: without it the avis is global, as in the app without a Plan.
"""

import argparse
import json
import sys
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

from running.application.feedback import (
    FeedbackInput,
    NotWritten,
    PlanRole,
    Written,
    facts_text,
    write_feedback,
)
from running.application.plan_generation import CallLog
from running.application.ports.facts import RunSummary
from running.domain.compliance import Compliance, RunLap, evaluate
from running.domain.feeling import Feeling
from running.domain.intensity import HrBand, IntensityRef, PaceBand
from running.domain.parameters import Parameters
from running.domain.plan import StoredWorkout, WorkoutStatus
from running.domain.session import (
    PlannedBlock,
    PlannedRepeat,
    PlannedStep,
    SessionType,
    Volume,
    VolumeUnit,
)
from running.domain.workout import StepKind

# The repository, or /app in the image, which has no .git (and whose parents[2] is /).
_HERE = Path(__file__).resolve()
REPO = next((d for d in _HERE.parents if (d / ".git").exists()), _HERE.parents[1])
REF = {  # only the type of target matters to the Conformité: the range is typed
    "pace": IntensityRef.T,
    "hr": IntensityRef.Z2,
}


def _pace(m_per_s: float | None) -> int | None:
    return round(1000 / m_per_s) if m_per_s else None


def step(raw: dict[str, Any]) -> PlannedStep:
    pace = PaceBand(*raw["pace"]) if "pace" in raw else None
    hr = HrBand(raw["hr"][0], raw["hr"][1], 1, 2) if "hr" in raw else None
    return PlannedStep(
        StepKind(raw["kind"]),
        REF["pace" if pace else "hr"],
        pace=pace,
        hr=hr,
        duration_s=raw.get("duration_s"),
        distance_m=raw.get("distance_m"),
    )


def blocks(raw: list[dict[str, Any]]) -> tuple[PlannedBlock, ...]:
    return tuple(
        PlannedRepeat(b["repeat"], tuple(step(s) for s in b["steps"]))
        if "repeat" in b
        else step(b)
        for b in raw
    )


def summary(activity: dict[str, Any]) -> RunSummary:
    """Same fields as gold_run, from the activity of intervals.icu."""
    return RunSummary(
        str(activity["id"]),
        datetime.fromisoformat(activity["start_date_local"]),
        int(activity.get("distance") or 0),
        int(activity.get("moving_time") or 0),
        activity.get("average_heartrate"),
        _pace(activity.get("gap")),
        activity.get("gap_model"),
    )


def laps(intervals: list[dict[str, Any]], streams: dict[str, Any]) -> list[RunLap]:
    """Same slices as gold_lap: each lap with its part of the HR and time streams."""
    hr = streams.get("heartrate") or []
    time_s = streams.get("time") or []
    out = []
    for lap in intervals:
        start, end = int(lap.get("start_index", 0)), int(lap.get("end_index", 0))
        out.append(
            RunLap(
                int(lap.get("moving_time") or 0),
                float(lap.get("distance") or 0.0),
                lap.get("average_heartrate"),
                _pace(lap.get("gap")),
                tuple(h or 0 for h in hr[start:end]),
                tuple(time_s[start:end]),
            )
        )
    return out


def workout(entry: dict[str, Any]) -> StoredWorkout:
    built = blocks(entry["blocks"])
    return StoredWorkout(
        id=uuid.uuid4(),
        plan_id=uuid.uuid4(),
        day=date.fromisoformat(entry["day"]),
        kind=SessionType(entry["kind"]),
        ref=IntensityRef.Z2,
        volume=Volume(1, VolumeUnit.METRES),  # unused by the Conformité
        purpose=entry.get("purpose", ""),
        justification=None,
        distance_m=0,
        duration_s=0,
        status=WorkoutStatus.DONE,
        blocks=built,
        snapshot={"name": entry.get("name", "")},
    )


def report_row(
    n: int, entry: dict[str, Any], compliance: Compliance, outcome, facts: str
) -> str:
    head = f"## {n}. {entry['day']} · {entry.get('name', entry['kind'])}"
    verdict = (
        f"Conformité : {compliance.status.value}"
        + (f", {compliance.score_pct} %" if compliance.score_pct is not None else "")
        + (f", code {compliance.code.value}" if compliance.code else "")
    )
    if isinstance(outcome, Written):
        avis = (
            f"- **Point fort** : {outcome.text.strength}\n"
            f"- **À améliorer** : {outcome.text.improvement}\n"
            f"- **Suite** : {outcome.text.consequence}\n"
            f"- tentatives : {outcome.attempts}"
        )
    else:
        avis = f"- **Avis indisponible** : {outcome.cause.value} ({outcome.code})"
    grade = (
        "| Justesse (0-2) | Utilité (0-2) | Répétitif (oui/non) | Chiffres vérifiés |\n"
        "| --- | --- | --- | --- |\n| | | | |"
    )
    return "\n\n".join(
        [
            head,
            f"Ressenti donné : {entry['feeling']} · {verdict}",
            avis,
            grade,
            "<details><summary>Faits transmis</summary>\n\n```\n"
            + facts
            + "\n```\n</details>",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if out.is_relative_to(REPO) or args.plan.resolve().is_relative_to(REPO):
        print("Rapport et plan restent hors du dépôt (AR30).", file=sys.stderr)
        return 2

    from running.adapters.credentials.env import EnvCredentials
    from running.adapters.intervals.client import IntervalsClient
    from running.adapters.intervals.source import IntervalsSource
    from running.adapters.llm.anthropic_llm import AnthropicLlm

    key = EnvCredentials().intervals_api_key(uuid.uuid4())  # one athlete (AD-16)
    source = IntervalsSource(IntervalsClient(key))
    llm = AnthropicLlm()
    p = Parameters()
    entries = sorted(json.loads(args.plan.read_text()), key=lambda e: e["day"])
    costs: list[CallLog] = []
    sections = []
    for n, entry in enumerate(entries, start=1):
        day = date.fromisoformat(entry["day"])
        activity = next(
            a for a in source.activities(day, day) if str(a["id"]) == entry["activity"]
        )
        streams = source.streams(entry["activity"])
        w = workout(entry)
        run_laps = laps(source.laps(entry["activity"]), streams)
        compliance = evaluate(w.blocks, run_laps, p)
        inp = FeedbackInput(
            summary(activity),
            Feeling(entry["feeling"]),
            compliance,
            w,
            PlanRole(**entry["role"]) if "role" in entry else None,
        )
        outcome: Written | NotWritten = write_feedback(inp, llm, p, costs.append)
        sections.append(report_row(n, entry, compliance, outcome, facts_text(inp)))
        print(f"{n}/{len(entries)} {entry['day']} : {type(outcome).__name__}")
    cost = sum(c.cost_eur for c in costs)
    header = (
        f"# Rejeu des avis (story 4.13)\n\n{len(entries)} Courses, {len(costs)} appels,"
        f" {cost:.2f} €. Seuil : aucun chiffre faux, et au moins 8 avis sur 10 utiles"
        " et non répétitifs. Sinon : corriger l'avis, puis rejouer avant le lancement."
    )
    out.write_text("\n\n".join([header, *sections]) + "\n")
    print(f"Rapport : {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
