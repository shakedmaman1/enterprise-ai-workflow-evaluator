"""Tests for CLI workflow helpers."""

from src.main import load_cases, run_workflow
from src.schemas import CaseInput


def test_load_cases_returns_forty_cases():
    cases = load_cases("data/cases.csv")
    assert len(cases) == 40


def test_load_cases_validates_first_case():
    cases = load_cases("data/cases.csv")
    first = cases[0]
    assert isinstance(first, CaseInput)
    assert first.case_id == "CASE-001"


def test_run_workflow_processes_three_cases(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    result = run_workflow(mode="mock", limit=3)

    assert result["total_loaded"] == 3
    assert result["successfully_processed"] == 3
    assert result["errors"] == 0
