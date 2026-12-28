"""AD-26 in the CI: decision facts stay apart from descriptive ones.

- every gold interface model declares exactly one usage, decision or descriptive;
- a decision model selects no descriptive fact (load, CTL, ATL, Form, temperature);
- silver and gold never extract an excluded signal (power, VO2max, HRV, stride
  dynamics, sleep stages and scores), nor the pace threshold of intervals.icu (AD-27);
- no decision use case reads the descriptive facts.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[3]
MODELS = ROOT / "data/dbt/models"
APPLICATION = ROOT / "backend/src/running/application"

DESCRIPTIVE_FACTS = re.compile(r"\b(load|training_load|ctl|atl|form|weather_temp\w*)\b")
EXCLUDED = re.compile(
    r"power|watts|vo2|hrv|stride|cadence|vertical|ground_contact|sleep_?score"
    r"|sleep_?quality|sleep_?stage|threshold_pace|pace_zone",
    re.IGNORECASE,
)
DECISION_USE_CASES = [
    "threshold.py",
    "history_import.py",
    "sync.py",
    "plans.py",
    "plan_generation.py",
    "publication.py",
    "attachment.py",
    "feelings.py",
    "compliance.py",
    "feedback.py",
    "cap_warning.py",
]


def gold_models() -> list[Path]:
    return sorted((MODELS / "gold").glob("*.sql"))


def meta(sql: str) -> dict[str, str]:
    found = re.search(r"config\(meta=\{(.*?)\}\)", sql)
    assert found, "every gold model declares its meta"
    return dict(re.findall(r"'(\w+)': '?(\w+)'?", found.group(1)))


@pytest.mark.parametrize("model", gold_models(), ids=lambda p: p.stem)
def test_interface_models_have_one_usage(model: Path) -> None:
    values = meta(model.read_text())
    if values.get("interface") == "true":
        assert values.get("usage") in ("decision", "descriptive")


@pytest.mark.parametrize("model", gold_models(), ids=lambda p: p.stem)
def test_decision_models_select_no_descriptive_fact(model: Path) -> None:
    sql = model.read_text()
    if meta(sql).get("usage") == "decision":
        body = re.sub(r"--.*", "", sql)
        assert not DESCRIPTIVE_FACTS.findall(body)


@pytest.mark.parametrize(
    "model", sorted(MODELS.glob("*/*.sql")), ids=lambda p: f"{p.parent.name}/{p.stem}"
)
def test_excluded_signals_are_never_extracted(model: Path) -> None:
    body = re.sub(r"--.*", "", model.read_text())
    assert not EXCLUDED.findall(body)


@pytest.mark.parametrize("module", DECISION_USE_CASES)
def test_decision_use_cases_never_read_descriptive_facts(module: str) -> None:
    source = (APPLICATION / module).read_text()
    assert "DescriptiveFacts" not in source
    assert "load_days" not in source
    assert "temperature_c" not in source


DOMAIN = ROOT / "backend/src/running/domain"
# Decision functions of the domain (AD-26): a trend never enters them (AR20).
DECISION_DOMAIN = [
    "compliance.py",
    "matrix.py",
    "guards.py",
    "attachment.py",
    "cap_warning.py",
    "method.py",
    "pace_threshold.py",
    "feedback.py",
]


@pytest.mark.parametrize("module", DECISION_DOMAIN)
def test_trends_never_enter_a_decision(module: str) -> None:
    source = (DOMAIN / module).read_text()
    assert "fitness_trends" not in source
    assert "hr_at_comparable_pace" not in source and "decoupling" not in source


@pytest.mark.parametrize("module", [*DECISION_USE_CASES])
def test_decision_use_cases_never_compute_a_trend(module: str) -> None:
    assert "fitness_trends" not in (APPLICATION / module).read_text()
