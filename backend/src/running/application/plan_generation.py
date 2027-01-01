"""A Plan generation cycle: the facts to the LLM, its skeleton back, checked (AD-7).

At most `llm_attempts` attempts within `llm_plan_cycle_s`. A refusal, a malformed
reply, an unknown number or a violated guard each cost one attempt; the next attempt
is told why. Nothing is shown or kept before every check passes.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from running.application.ports.llm import Llm, LlmReply, LlmRequest, LlmUnavailable
from running.domain.guards import Violation, km
from running.domain.intensity import DANIELS, approx_pace, resolve_pace
from running.domain.llm_cost import Usage, cost_eur
from running.domain.llm_output import (
    SKELETON_SCHEMA,
    RejectedOutput,
    allowed_numbers,
    check_numbers,
    parse_skeleton,
)
from running.domain.method import intensity_budget
from running.domain.plan_generation import (
    Candidate,
    GenerationInput,
    PreviousPlan,
    build_candidate,
)
from running.domain.recovery import first_periods, recovery_end_on
from running.domain.taper import taper_from, taper_weeks

DAY_NAMES = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")

SYSTEM = """Tu es l'entraîneur de course à pied d'une application personnelle. Tu \
proposes un plan d'entraînement : pour chaque séance, la date, le type, sa structure \
complète en blocs et une justification courte. Tu structures toi-même chaque séance \
selon son rôle et le moment du plan : échauffement, travail, récupérations, retour au \
calme, répétitions. Chaque bloc porte une référence d'intensité ; l'application en \
calcule l'allure ou la fréquence cardiaque et vérifie des garde-fous fixes : tu ne \
donnes jamais d'allure ni de fréquence cardiaque.

Règles d'écriture des textes (justifications et récit du plan) :
- en français, concrets, sans flatterie ni jargon non expliqué ;
- n'écris AUCUN nombre qui ne figure pas dans les faits fournis, à part ceux des \
blocs de la séance justifiée et un numéro de semaine du plan ; pas de date dans les \
textes ;
- une justification tient en une phrase ; le récit du plan en trois phrases au plus ;
- une blessure se mentionne sans diagnostic.

Réponds uniquement avec le JSON demandé."""


@dataclass(frozen=True)
class CallLog:
    usage: str
    model: str
    effort: str
    attempt: int
    input_tokens: int
    output_tokens: int
    cost_eur: float
    duration_s: float
    outcome: str  # ok, or the rejection code
    detail: str = ""  # why it was rejected, never the prompt (NFR4)


@dataclass(frozen=True)
class Generated:
    candidate: Candidate
    attempts: int
    duration_s: float


@dataclass(frozen=True)
class Failed:
    code: str  # GUARD, LLM_UNAVAILABLE, TIMEOUT, REJECTED
    message: str
    attempts: int
    duration_s: float
    violations: tuple[Violation, ...] = ()


type Outcome = Generated | Failed


def _pace(seconds: float) -> str:
    s = round(seconds)
    return f"{s // 60}:{s % 60:02d}"


def facts_text(inp: GenerationInput) -> str:
    """The facts the LLM is given, in words. Every number of its texts must be one of
    these (AD-7)."""
    p = inp.settings.parameters
    threshold = inp.settings.threshold_s_per_km
    goal = inp.goal
    weeks = (goal.target_day - inp.first_day).days // 7 + 1
    recent = sorted(inp.done, key=lambda r: r.day)
    last30 = [r for r in recent if r.day > inp.today - timedelta(days=30)]
    longest = max((r.distance_m for r in last30), default=0)
    weekly = inp.method.weekly_km
    easy_pace = approx_pace(2, threshold, p).middle
    budget = intensity_budget(round(weekly * easy_pace), inp.method.method, p)
    paces = "\n".join(
        f"- {ref.value} : {_pace(b.high)} à {_pace(b.low)} /km"
        for ref in DANIELS
        for b in [resolve_pace(ref, threshold, p)]
    )
    if goal.race:
        end = (
            f"Le plan commence le {inp.first_day.isoformat()} et finit le "
            f"{goal.target_day.isoformat()}, jour de l'épreuve, soit {weeks} semaines."
        )
        kind = (
            "- c'est une épreuve : l'application pose elle-même la séance « Épreuve » "
            f"le {goal.target_day.isoformat()} ; ne prévois aucune séance ce jour-là."
        )
    else:
        end = (
            f"Le plan commence le {inp.first_day.isoformat()} et finit au plus tard "
            f"le {goal.target_day.isoformat()}, date cible, soit {weeks} semaines."
        )
        kind = (
            "- c'est une date cible, pas une épreuve : aucune séance d'épreuve, pas "
            "d'affûtage imposé."
        )
    lines = [
        f"Aujourd'hui : {inp.today.isoformat()} ({DAY_NAMES[inp.today.weekday()]}).",
        end,
        "",
        "Objectif :",
        f"- distance : {km(goal.distance_m)} ; chrono visé : {_hms(goal.time_s)}.",
        kind,
    ]
    if goal.race:
        start = taper_from(goal.target_day, goal.distance_m, p)
        low, high = p.taper_drop_pct
        lines.append(
            f"- affûtage à partir du lundi {start.isoformat()} "
            f"({taper_weeks(goal.distance_m, p)} semaines, semaine de l'épreuve "
            f"comprise) : le volume moyen de ces semaines baisse de {low} à {high} % "
            "par rapport à la dernière semaine non allégée d'avant ; garde le même "
            "nombre de séances (une de moins au plus) et une séance de qualité par "
            "semaine, sauf la semaine de l'épreuve. La répartition de l'intensité et "
            "le rythme des semaines allégées ne s'y appliquent pas."
        )
    if inp.realistic_time_s:
        lines.append(f"- chrono jugé réaliste : {_hms(inp.realistic_time_s)}.")
    if goal.secondary:
        lines.append("- objectifs secondaires : " + " ; ".join(goal.secondary) + ".")
    lines += [
        "",
        "Coureur :",
        f"- seuil d'allure : {_pace(threshold)} /km.",
        f"- volume moyen récent : {weekly:.0f} km par semaine.",
        f"- plus longue course des 30 derniers jours : {km(longest)}.",
        f"- jours disponibles : {', '.join(DAY_NAMES[d] for d in sorted(inp.preferences.available_days))}.",  # noqa: E501
        f"- jour de la sortie longue : {DAY_NAMES[inp.preferences.long_run_day]}.",
        f"- {goal.max_sessions_per_week} séances par semaine, choisi par le coureur : "
        "place-les toutes, sur des jours disponibles différents.",
    ]
    for start, end in inp.preferences.unavailable:
        lines.append(f"- indisponible du {start.isoformat()} au {end.isoformat()}.")
    if inp.injuries_current:
        lines.append(f"- blessures actuelles : {inp.injuries_current}")
    if inp.injuries_past:
        lines.append(f"- blessures passées : {inp.injuries_past}")
    lines += [
        "",
        f"Méthode choisie par l'application : {inp.method.reason}",
        "Allures Daniels de ce coureur (pour information, l'app les applique) :",
        paces,
        "",
        "Garde-fous vérifiés par l'application (un plan qui en franchit un est "
        "refusé) :",
        f"- aucune séance ne dépasse de plus de {p.run_cap_pct - 100} % la plus "
        f"longue course des {p.run_cap_window_days} jours précédents, séances "
        "prévues comprises ;",
        f"- aucune semaine (lundi à dimanche) ne dépasse de plus de "
        f"{p.weekly_cap_pct - 100} % la dernière semaine non allégée, les courses "
        "déjà faites de la semaine en cours comprises ;",
        f"- une semaine allégée (au plus {p.light_week_pct} % de la précédente non "
        f"allégée) revient toutes les {p.light_week_every[0]} à "
        f"{p.light_week_every[1]} semaines ;",
        "- une séance par jour au plus, seulement les jours disponibles, la sortie "
        "longue seulement son jour, rien pendant une indisponibilité ;",
        f"- chaque semaine a exactement {goal.max_sessions_per_week} séances, "
        "l'épreuve non comptée ; une de moins au plus pour la première et la "
        "dernière semaine si elles sont incomplètes, une semaine allégée, "
        "l'affûtage et la semaine de l'épreuve, ou autant que de jours possibles "
        "s'il y en a moins ;",
        "- chaque séance a un vrai rôle dans la semaine (sortie longue, séance de "
        "qualité, footing d'endurance, récupération) et une durée utile pour ce "
        "rôle ; construis la semaine autour de ces rôles et fais progresser le "
        "plan de semaine en semaine, sans réduire une séance à un trajet de "
        "quelques minutes pour en caser une de plus ;",
        "- la répartition de l'intensité se vérifie dans CHAQUE semaine, y compris "
        "la première et la dernière, sur le temps total prévu de la semaine "
        "(échauffements et retours au calme compris) : une semaine courte a donc "
        "moins de place pour l'intensité ;",
    ]
    if inp.method.method == "daniels":
        lines.append(
            f"- par semaine, au moins {p.daniels_easy_min_pct} % du temps en "
            f"endurance (Z1, Z2 ou E), au plus {p.daniels_t_max_pct} % en T (seuil), "
            f"{p.daniels_i_max_pct} % en I et {p.daniels_r_max_pct} % en R : pour "
            f"{weekly:.0f} km par semaine, environ {budget['T']} min de T, "
            f"{budget['I']} min de I et {budget['R']} min de R au plus."
        )
    else:
        lines.append(
            f"- par semaine, au moins {p.polarized_easy_min_pct} % du temps en Z1-Z2, "
            f"au plus {p.polarized_z3_max_pct} % en Z3 et au moins "
            f"{p.polarized_hard_min_pct} % en Z4-Z5."
        )
    lines += ["", *_previous_lines(inp.previous)]
    if inp.revision:
        lines += [
            "",
            "Révision : propose la suite du Plan en cours à partir de demain, en "
            "partant de ce que le coureur a réellement fait."
            + (
                " Moins de 4 semaines avant l'Objectif : pas de semaine allégée ni "
                "de bande d'intensités imposées ; garde les plafonds et un affûtage "
                "raccourci."
                if inp.short_revision
                else ""
            ),
        ]
    if inp.recovery is not None:
        m = inp.recovery
        p = inp.settings.parameters
        end = recovery_end_on(m, p)
        lines += [
            "",
            f"Mode Reprise : reprise le {m.started_on.isoformat()} après un arrêt "
            f"(dernière course le {m.last_run_before.isoformat()}). Première "
            "semaine complète au plus "
            f"{m.last_normal_week_volume_m * p.recovery_volume_pct // 100} m, "
            f"{_already_run(inp)}"
            "première séance au plus "
            f"{m.last_normal_week_longest_m} m, aucun bloc à allure de course "
            f"(GOAL) avant le {end.isoformat()}, l'Épreuve exceptée. Les allures "
            "tiennent déjà compte de l'arrêt.",
        ]
    if inp.illness:
        lines += [
            "",
            "Imprévu en cours (maladie ou blessure), à respecter tel quel : "
            f"{inp.illness}",
        ]
    if inp.instructions:
        lines += ["", "Consignes du coureur, de la plus ancienne à la plus récente :"]
        lines += [f"- {c}" for c in inp.instructions]
    return "\n".join(lines)


def _already_run(inp: GenerationInput) -> str:
    """What the runs since the comeback leave of the first week's volume (AD-28)."""
    assert inp.recovery is not None
    out = ""
    for start, end, limit in first_periods(inp.recovery, inp.settings.parameters):
        run = sum(r.distance_m for r in inp.done if start <= r.day < end)
        if run and end > inp.first_day:
            out += (
                f"du {start.isoformat()} au {(end - timedelta(days=1)).isoformat()}, "
                f"{run} m sont déjà courus : il reste {max(0, limit - run)} m, "
            )
    return out


FEELING_WORDS = {"easy": "facile", "normal": "normal", "hard": "dur"}


def _previous_lines(prev: PreviousPlan | None) -> list[str]:
    """The last Bilan's decision facts (story 5.6), or nothing to cite."""
    if prev is None:
        return [
            "Aucun plan précédent : la raison du plan ne cite aucun plan passé ni "
            "aucune référence."
        ]
    when = "provisoire, à aujourd'hui" if prev.provisional else "figé"
    chrono = (
        f"{_hms(prev.chrono_s)} pour {_hms(prev.goal_time_s)} visé"
        if prev.chrono_s is not None
        else f"pas de chrono ({_hms(prev.goal_time_s)} visé)"
    )
    lines = [
        f"Bilan du plan précédent ({when}), du {prev.first_day.isoformat()} au "
        f"{prev.last_day.isoformat()} :",
        f"- objectif : {km(prev.goal_distance_m)} ; chrono : {chrono}.",
        f"- volume : {km(prev.done_m)} courus sur {km(prev.planned_m)} prévus ; "
        f"séances : {prev.sessions_done} réalisées sur {prev.sessions_planned}.",
        "- conformité moyenne : "
        + (
            f"{prev.compliance_pct} %."
            if prev.compliance_pct is not None
            else "non évaluée."
        ),
        "- ressentis : "
        + ", ".join(f"{n} {FEELING_WORDS.get(k, k)}" for k, n in prev.feelings)
        + ".",
    ]
    if prev.ctl is not None:
        lines.append(
            f"- CTL, pour contexte seulement (aucune règle ne la lit) : "
            f"{prev.ctl[0]:.0f} puis {prev.ctl[1]:.0f}."
        )
    lines.append(
        "La raison du plan (plan_rationale) cite ce Bilan en une ligne, avec ses "
        "chiffres tels quels."
    )
    return lines


def _hms(seconds: int) -> str:
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    if h:
        return f"{h} h {m:02d}" + (f" min {s:02d}" if s else "")
    return f"{m} min {s:02d}"


KINDS_TEXT = """Types (« type ») et le travail (active) qu'ils prennent :
- easy (footing) : Z1, Z2 ou E ; long (sortie longue) : Z2 ou E, avec si besoin \
des blocs en M, Z3 ou GOAL ; recovery (récupération) : Z1 ;
- tempo : M ou Z3 ; threshold (seuil) : T ou Z4, avec si besoin des paliers en M \
ou Z3 ; interval (fractionné) : I, R ou Z5, avec si besoin des blocs en T, Z4, M \
ou Z3 ; race_pace (allure de course) : GOAL ;
- hills (côtes) : Z4 ou Z5, guidées au cardio ; chaque côte dure 10 à 180 s, \
toujours en secondes ; la récupération se fait en redescendant, en Z1 ;
- strides (footing avec lignes droites) : un footing en Z2 ou E, plus au plus 12 \
lignes droites en R de 30 s ou 200 m au plus chacune ; elles ne comptent pas \
dans la répartition de l'intensité ;
- test (séance test) : un seul effort à fond, T pour un test de 20 à 30 min ou \
de 3 à 5 km, I pour un test de 5 à 6 min ; le coureur recale son seuil lui-même \
avec le résultat ; un test ne compte pas dans la répartition de l'intensité.
Chaque séance peut aussi avoir des parties faciles en Z1, Z2 ou E. \
Échauffement, récupérations et retour au calme sont en Z1, Z2 ou E ; un \
échauffement ou un retour au calme dure au plus 30 min ou 6 km, et un bloc se \
répète au plus 30 fois.

Formats (« format ») : la forme de la séance dans son type ; « classic » si \
aucun ne convient :
- short_intervals (VMA courte, interval) : efforts courts, 30/30, 10 × 400 m ;
- long_intervals (VMA longue, interval) : 5 × 1000 m, 4 × 1600 m ;
- repetitions (répétitions, interval) : efforts très courts en R, récupération \
complète ;
- cruise_intervals (seuil fractionné, threshold) : 3 × 10 min au seuil, 1 à \
2 min de récupération ;
- pyramid (pyramide, interval ou threshold) : des efforts qui s'allongent puis \
diminuent, comme 200-400-800-400-200 ;
- fartlek (tempo, threshold ou interval) : des changements d'allure dans un \
footing, comme 6 × (2 min vite, 2 min facile) ;
- progression (sortie progressive, tempo, threshold ou race_pace) : des paliers \
de plus en plus rapides, de Z2 jusqu'à la référence du type ;
- fast_finish (sortie longue, fin rapide, long) : la fin de la sortie longue en M \
ou GOAL ;
- long_race_pace (sortie longue, allure course, long) : des blocs à GOAL dans la \
sortie longue.
Varie les séances de qualité d'une semaine à l'autre selon la période du plan et \
l'objectif ; un test au plus toutes les 4 semaines, jamais pendant l'affûtage, et \
seulement s'il sert."""

FORMAT = (
    """Format de chaque séance :
- date, type, format, blocks et justification ;
- blocks : la séance entière, dans l'ordre. Chaque bloc a « repeat » (1 pour un bloc \
simple, plus pour répéter ses étapes, comme 6 fois fraction puis récupération) et \
ses étapes. Chaque étape a un « kind » (warmup, active, recovery, cooldown), une \
référence « intensity_ref », et une durée en secondes (unit "s") ou une distance en \
mètres (unit "m") dans « amount » ;
- un footing, une sortie longue ou une récupération peut tenir en un seul bloc de \
travail ; une séance de qualité a d'habitude un échauffement et un retour au calme, \
dont tu choisis la durée selon la séance ;
- le plan couvre toutes les semaines jusqu'à la date cible.

"""
    + KINDS_TEXT
)


def prompt_text(inp: GenerationInput, previous_errors: list[str]) -> str:
    parts = [facts_text(inp), "", FORMAT]
    if previous_errors:
        parts += ["", "Ta proposition précédente a été refusée :"]
        parts += [f"- {e}" for e in previous_errors]
        parts.append("Corrige ces points.")
    return "\n".join(parts)


def generate(
    inp: GenerationInput,
    llm: Llm,
    log: Callable[[CallLog], None],
    monotonic: Callable[[], float] = time.monotonic,
) -> Outcome:
    p = inp.settings.parameters
    start = monotonic()
    weeks = (inp.goal.target_day - inp.first_day).days // 7 + 1
    errors: list[str] = []
    last_violations: tuple[Violation, ...] = ()
    attempt = 0
    longest_s = 0.0  # the longest attempt so far
    for attempt in range(1, p.llm_attempts + 1):
        began = monotonic()
        remaining = p.llm_plan_cycle_s - (began - start)
        # No attempt that cannot finish: the longest so far says how long one takes.
        if remaining <= 0 or remaining < longest_s:
            attempt -= 1
            break
        request = LlmRequest(
            usage="plan",
            model=p.llm_plan_model,
            effort=p.llm_plan_effort,
            system=SYSTEM,
            prompt=prompt_text(inp, errors),
            schema=SKELETON_SCHEMA,
            timeout_s=remaining,
        )
        try:
            reply = llm.complete(request)
        except LlmUnavailable as error:
            log(call_log(request, attempt, None, error.code, p.eur_per_usd))
            if error.code == "LLM_TIMEOUT" and last_violations:
                break  # out of time after refusals: the guard is the real cause
            code = "TIMEOUT" if error.code == "LLM_TIMEOUT" else "LLM_UNAVAILABLE"
            return Failed(code, str(error), attempt, monotonic() - start)
        longest_s = max(longest_s, monotonic() - began)
        try:
            candidate = _check(reply, inp, weeks, errors)
        except RejectedOutput as rejected:
            log(
                call_log(
                    request, attempt, reply, rejected.code, p.eur_per_usd, str(rejected)
                )
            )
            errors = [str(rejected)]
            continue
        if candidate.violations:
            log(
                call_log(
                    request,
                    attempt,
                    reply,
                    "GUARD",
                    p.eur_per_usd,
                    " | ".join(v.message for v in candidate.violations),
                )
            )
            last_violations = candidate.violations
            errors = [v.message for v in candidate.violations[:10]]
            continue
        log(call_log(request, attempt, reply, "ok", p.eur_per_usd))
        return Generated(candidate, attempt, monotonic() - start)
    if last_violations:
        return Failed(
            "GUARD",
            last_violations[0].message,
            attempt,
            monotonic() - start,
            last_violations,
        )
    if errors:
        return Failed("REJECTED", errors[0], attempt, monotonic() - start)
    return Failed("TIMEOUT", "délai dépassé", attempt, monotonic() - start)


def _check(
    reply: LlmReply, inp: GenerationInput, weeks: int, errors: list[str]
) -> Candidate:
    if reply.text is None:
        raise RejectedOutput("REFUSED", "le modèle a refusé de répondre")
    skeleton = parse_skeleton(reply.text, inp.first_day, inp.goal.target_day)
    # The format rules and the previous errors are given too: their numbers are facts.
    given = "\n".join([facts_text(inp), FORMAT, *errors])
    allowed = allowed_numbers(given, skeleton, weeks)
    check_numbers(
        [skeleton.rationale, *(s.justification for s in skeleton.sessions)], allowed
    )
    return build_candidate(skeleton, inp)


def call_log(
    request: LlmRequest,
    attempt: int,
    reply: LlmReply | None,
    outcome: str,
    eur_per_usd: float,
    detail: str = "",
) -> CallLog:
    p_eur = 0.0
    tokens_in = tokens_out = 0
    duration = 0.0
    model = request.model
    if reply is not None:
        model = reply.model
        tokens_in, tokens_out = reply.input_tokens, reply.output_tokens
        duration = reply.duration_s
        p_eur = cost_eur(
            Usage(
                reply.model,
                reply.input_tokens,
                reply.output_tokens,
                reply.cache_read_tokens,
                reply.cache_write_tokens,
            ),
            eur_per_usd,
        )
    return CallLog(
        usage=request.usage,
        model=model,
        effort=request.effort,
        attempt=attempt,
        input_tokens=tokens_in,
        output_tokens=tokens_out,
        cost_eur=p_eur,
        duration_s=duration,
        outcome=outcome,
        detail=detail,
    )
