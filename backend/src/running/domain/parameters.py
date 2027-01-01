"""Adjustable values (AD-11). Defaults live here; a parameter_set version pins them.

Only the values the stories built so far use are here; later stories add theirs.
A change of a default only reaches the athlete through a new parameter_set version.
"""

from dataclasses import asdict, dataclass, fields
from typing import Any


@dataclass(frozen=True)
class Parameters:
    # import (AD-2, AD-6)
    import_batch_days: int = 30
    stream_depth_days: int = 400  # at least 12 months
    history_ready_months: int = 12
    # A sync reads again this many days before the last successful one: late uploads,
    # edits and deletions of recent activities are seen (AD-6).
    sync_overlap_days: int = 7
    # pace threshold (AD-27)
    threshold_distances_m: tuple[int, ...] = (1609, 3000, 5000, 10000)
    threshold_min_distances: int = 2
    threshold_window_days: int = 112  # 16 weeks
    threshold_bootstrap_window_days: int = 365  # 12 months
    threshold_min_s_per_km: int = 150  # 2:30 /km
    threshold_max_s_per_km: int = 600  # 10:00 /km
    # A new estimate is proposed only this far from the one in force (7.8, 8.5).
    threshold_change_min_s: int = 3
    # Story 8.5 (AD-27): reestimated when nothing was estimated for 5 weeks (4 to 6).
    threshold_review_days: int = 35
    # profile (FR-2, FR-3)
    hr_zone_count: int = 5
    trend_days: int = 28
    # pace tables, in % of the threshold speed (ADR 0005, AD-8, AD-11)
    pace_zone_pct: tuple[tuple[float, float], ...] = (
        (65.0, 78.0),
        (78.0, 88.0),
        (88.0, 95.0),
        (95.0, 101.0),
        (101.0, 115.0),
    )
    daniels_e_pct: tuple[float, float] = (74.0, 81.0)
    daniels_m_pct: tuple[float, float] = (92.0, 95.0)
    daniels_t_pct: tuple[float, float] = (98.0, 102.0)
    daniels_i_pct: tuple[float, float] = (106.0, 109.0)
    daniels_r_pct: tuple[float, float] = (114.0, 118.0)
    goal_pace_width_s: int = 3  # GOAL range: race pace ± this (AR35)
    # guards (FR-5, AD-12, AR36)
    # of the longest run of the window; 110 until 2026-12-31 (story 3.3, old plan)
    run_cap_pct: int = 115
    run_cap_window_days: int = 30
    cap_horizon_days: int = 7  # ⚠️ on the Séances of the next 7 days (FR18)
    # Trends of fond (story 4.18): descriptive, shown only (AD-26)
    trend_window_days: int = 56
    trend_pace_band_s: int = 10  # « comparable pace »: within 10 s/km
    trend_min_runs: int = 3
    trend_decoupling_min_s: int = 2400
    weekly_cap_pct: int = 110  # of the last week that was not light
    light_week_pct: int = 75  # a light week is at most this of the last normal one
    light_week_every: tuple[int, int] = (3, 4)  # a light week every 3 or 4 weeks
    # séance test (Badr, 2027-01-01): spaced out, never just before the Épreuve
    test_min_gap_days: int = 28
    test_race_gap_days: int = 14
    # Méthode (FR-5, story 3.3)
    method_weeks: int = 8  # mean of the last 8 weeks that were not light
    method_lookback_weeks: int = 12
    polarized_above_km: int = 70
    daniels_easy_min_pct: int = 50  # « la majorité du temps en allure E » (AD-12)
    daniels_t_max_pct: int = 10
    daniels_i_max_pct: int = 8
    daniels_r_max_pct: int = 5
    polarized_easy_min_pct: int = 75
    polarized_z3_max_pct: int = 10
    polarized_hard_min_pct: int = 10
    # chrono (AD-13, story 3.6) and stop (FR-24, story 3.8)
    chrono_record_days: int = 183  # records of the last 6 months
    chrono_weeks_per_point: int = 5
    chrono_max_gain: int = 4
    stop_days: int = 14
    # attachment (AD-22, story 4.1): a run under this share of the planned distance
    # is only proposed
    attach_short_pct: int = 50
    # Conformité (FR13, AD-22)
    compliance_pace_tolerance_s: int = 5  # 4:00–4:10 holds from 3:55 to 4:15
    compliance_hr_in_zone_pct: int = 80
    compliance_hr_min_step_s: int = 300  # shorter HR Blocs are « non jugé »
    compliance_hr_long_step_s: int = 3600  # past it, the first two thirds only
    compliance_respected_pct: int = 80
    # LLM (AD-7, NFR4)
    llm_plan_model: str = "claude-opus-5-5"
    llm_plan_effort: str = "medium"
    llm_attempts: int = 3
    llm_plan_cycle_s: int = 300  # 5 min for a whole Plan cycle
    llm_feedback_model: str = "claude-opus-5-5"
    llm_feedback_effort: str = "low"
    llm_feedback_cycle_s: int = 90  # NFR9: 3 attempts within 90 s
    # « Demander un changement à l'IA » (story 6.7): one week, 3 attempts, 90 s.
    llm_edit_model: str = "claude-opus-5-5"
    llm_edit_effort: str = "low"
    llm_edit_cycle_s: int = 90
    feedback_max_relaunches: int = 2
    llm_budget_eur: float = 10.0
    llm_budget_alert_pct: int = 80
    eur_per_usd: float = 0.9
    # Taper before an Épreuve (story 5.2, AR35): weeks by distance range, then the drop
    taper_weeks_by_distance: tuple[tuple[int, int], ...] = ((30000, 2), (250000, 3))
    taper_drop_pct: tuple[int, int] = (41, 60)
    # Backup and lake maintenance (story 4.14, AR41)
    backup_keep_days: int = 30
    backup_max_age_h: int = 36  # a missed night shows ⚠️ the next morning
    lake_snapshot_keep_days: int = 7
    # « Malade » (story 6.5, FR17): days counted from the declaration day, J0.
    sick_fever_rest_days: int = 5  # fever or below the neck: J0 to J4 cancelled
    sick_fever_normal_day: int = 10  # back to normal at J10, after the reprise
    sick_return_gap_days: int = 2  # reprise by steps at least 48 h apart
    sick_return_pct: tuple[int, int] = (50, 75)  # first steps, then the next ones
    sick_mild_endurance_days: int = 5  # above the neck: endurance only until J5
    sick_mild_shorten_pct: int = 67  # today's Séance shortened by a third
    # « Blessé », douleur légère (story 7.1): 7 days of footings at 70 %.
    injury_light_days: int = 7
    injury_light_pct: int = 70
    # Mode Reprise (story 7.6, AD-28): its shortest length, the first week's volume
    # as a % of the last normal week, and the detraining factor (% of the speed)
    # by length of the break. Values to validate (AD-11).
    recovery_min_days: int = 14
    recovery_volume_pct: int = 50
    recovery_factor_pct: tuple[tuple[int, int], ...] = ((14, 95), (28, 90))
    # Surmenage (epic 8, AD-29): Ligne de base of at least 28 measured days within
    # the 60 before the last 7; a signal is degraded when the mean of the last 7 days
    # (4 measured at least) is this many spreads on the worse side. Provisional
    # until tools/calibrate (story 8.3); observation only by default (AR45).
    overload_baseline_min_days: int = 28
    overload_baseline_window_days: int = 60
    overload_recent_days: int = 7
    overload_recent_min_days: int = 4
    overload_gap_spreads: float = 1.0
    overload_hard_streak: int = 3
    overload_observation_only: bool = True
    overload_calibrated: bool = False  # set by a retained calibration (story 8.3)
    # An alert up to 3 days before or after a dated episode counts for it (8.3).
    overload_calibration_lead_days: int = 3
    # The lightening (story 8.4, addendum §2.2): one signal, then both; all endurance.
    overload_light_pct: tuple[int, int] = (20, 40)
    overload_light_days: int = 7
    # The two guards that compare with the history (RUN_CAP, WEEKLY_VOLUME). Off only
    # for an account without recent runs, by tools/guards.py: never by default.
    history_guards: bool = True
    # The rules after a break: Mode Reprise and the stop refusal (AR54, AD-28). Off
    # with the history guards, by tools/guards.py, for a first Plan Badr wants
    # built on his choices alone (2026-12-31): never by default.
    comeback_rules: bool = True

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, values: dict[str, Any]) -> "Parameters":
        known = {f.name: f for f in fields(cls)}
        kept = {k: v for k, v in values.items() if k in known}
        for name, value in kept.items():
            if isinstance(getattr(cls(), name), tuple):
                kept[name] = _tuples(value)
        return cls(**kept)


def _tuples(value: Any) -> Any:
    """JSON lists back to the tuples of the defaults, nested ones included."""
    if isinstance(value, list):
        return tuple(_tuples(item) for item in value)
    return value
