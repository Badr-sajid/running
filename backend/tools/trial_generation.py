"""Trial generation of story 3.4 (AR70): can the LLM produce a compliant Plan?

A synthetic runner, several target-date Objectifs, the real guards and real calls to
the Claude API. Reports the success rate within 3 attempts, the durations, the cost
and the projected monthly cost (NFR4). No personal data: the runner is made up.

    set -a; . ./.env; set +a; uv run python tools/trial_generation.py --runs 10
"""

import argparse
import json
import sys
import time
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from running.adapters.clock.system import SystemClock
from running.adapters.llm.anthropic_llm import AnthropicLlm
from running.application.plan_generation import CallLog, Generated, generate
from running.application.ports.llm import LlmReply, LlmRequest
from running.domain.guards import DoneRun, Preferences
from running.domain.hr_zones import to_five
from running.domain.intensity import goal_pace
from running.domain.llm_cost import Usage, cost_eur
from running.domain.method import choose
from running.domain.parameters import Parameters
from running.domain.plan_generation import GenerationInput, Goal
from running.domain.session import Settings

FIXTURE = Path(__file__).parents[1] / "tests/fixtures/llm/plan_replies.json"
P = Parameters()
THRESHOLD = 265
ZONES = to_five((130, 145, 158, 170, 185))
# Tuesday, Thursday, Saturday and Sunday; long run on Sunday; 4 a week at most.
PREFS = Preferences(frozenset({1, 3, 5, 6}), 6, (), 4)
GOALS = [
    ("10 km en 8 semaines", 10000, 45 * 60, 8, ()),
    ("semi en 12 semaines", 21097, 98 * 60, 12, ("ne pas me blesser",)),
    ("marathon en 16 semaines", 42195, 215 * 60, 16, ()),
    ("5 km en 6 semaines", 5000, 21 * 60 + 30, 6, ()),
    ("10 km en 10 semaines", 10000, 44 * 60, 10, ("courir plus régulier",)),
]
# Estimates for the monthly projection (NFR4): 15 Feedbacks and 5 requests to the AI.
FEEDBACK_TOKENS = (4000, 1500)
REQUEST_TOKENS = (8000, 4000)


def synthetic_history(today: date) -> list[DoneRun]:
    """12 weeks, 4 runs a week around 40 km, a light week every 4 weeks."""
    runs = []
    monday = today - timedelta(days=today.weekday()) - timedelta(weeks=12)
    for week in range(12):
        factor = 0.7 if week % 4 == 3 else 1 + 0.03 * (week % 4)
        start = monday + timedelta(weeks=week)
        for offset, km in ((1, 8), (3, 9), (5, 7), (6, 15)):
            runs.append(
                DoneRun(start + timedelta(days=offset), round(km * 1000 * factor))
            )
    return [r for r in runs if r.day < today]


def trial_input(today: date, index: int, p: Parameters = P) -> GenerationInput:
    """The synthetic runner and the Objectif number `index` of GOALS."""
    _, distance, chrono, weeks, secondary = GOALS[index]
    done = synthetic_history(today)
    return GenerationInput(
        today=today,
        goal=Goal(distance, chrono, today + timedelta(weeks=weeks), 4, secondary),
        preferences=PREFS,
        done=tuple(done),
        settings=Settings(THRESHOLD, p, ZONES, goal_pace(chrono, distance, p)),
        method=choose(done, today, p),
        injuries_past="tendinite d'Achille il y a deux ans",
    )


class RecordingLlm:
    def __init__(self, inner: AnthropicLlm) -> None:
        self.inner = inner
        self.replies: list[str] = []

    def complete(self, request: LlmRequest) -> LlmReply:
        reply = self.inner.complete(request)
        if reply.text:
            self.replies.append(reply.text)
        return reply


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--record", action="store_true", help="save replies as fixture")
    parser.add_argument("--effort", default=P.llm_plan_effort)
    parser.add_argument("--goals", help="goal numbers, such as 3,2 (default all)")
    args = parser.parse_args()
    p = replace(P, llm_plan_effort=args.effort)
    chosen = [int(g) - 1 for g in args.goals.split(",")] if args.goals else None
    today = SystemClock().now().date()
    llm = RecordingLlm(AnthropicLlm())
    logs: list[CallLog] = []
    results = []
    recorded = []
    for n in range(args.runs):
        index = chosen[n % len(chosen)] if chosen else n % len(GOALS)
        label = GOALS[index][0]
        inp = trial_input(today, index, p)
        before = len(logs)
        started = time.monotonic()
        outcome = generate(inp, llm, logs.append)
        calls = logs[before:]
        cost = sum(c.cost_eur for c in calls)
        first = calls[0].duration_s if calls else 0.0
        ok = isinstance(outcome, Generated)
        results.append((label, ok, outcome.attempts, first, cost))
        print(
            f"{n + 1:2}. {label:26} {'✅' if ok else '❌'}"
            f" {outcome.attempts} tentative(s),"
            f" 1re {first:.0f} s, total {time.monotonic() - started:.0f} s,"
            f" {cost:.3f} €  {' / '.join(c.outcome for c in calls)}"
        )
        for c in calls:
            if c.detail:
                print(f"     tentative {c.attempt} : {c.detail[:300]}")
        if not ok:
            print(f"     {outcome.code} : {outcome.message}")  # type: ignore[union-attr]
        if ok and args.record and llm.replies:
            recorded.append(
                {
                    "goal": label,
                    "index": index,
                    "today": today.isoformat(),
                    "reply": llm.replies[-1],
                }
            )
    succeeded = sum(1 for r in results if r[1])
    plan_cost = sum(r[4] for r in results) / len(results)
    worst_first = max(r[3] for r in results)
    feedback = cost_eur(Usage(P.llm_plan_model, *FEEDBACK_TOKENS), P.eur_per_usd)
    request = cost_eur(Usage(P.llm_plan_model, *REQUEST_TOKENS), P.eur_per_usd)
    monthly = plan_cost + 15 * feedback + 5 * request
    print("Rapport (AR70)")
    print(f"  réussite en 3 tentatives : {succeeded}/{len(results)}  (seuil 9/10)")
    print(f"  1re tentative la plus longue : {worst_first:.0f} s  (seuil 120 s)")
    print(f"  coût moyen d'un Plan : {plan_cost:.3f} €")
    print(
        f"  coût mensuel projeté : {monthly:.2f} €  (1 Plan, 15 Feedbacks à "
        f"{feedback:.3f} €, 5 demandes à {request:.3f} € ; seuil 10 €)"
    )
    tokens_in = sum(c.input_tokens for c in logs)
    tokens_out = sum(c.output_tokens for c in logs)
    print(
        f"  tokens : {tokens_in} en entrée, {tokens_out} en sortie, {len(logs)} appels"
    )
    if args.record:
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(json.dumps(recorded, indent=1, ensure_ascii=False) + "\n")
    ok = succeeded * 10 >= 9 * len(results) and worst_first < 120 and monthly < 10
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
