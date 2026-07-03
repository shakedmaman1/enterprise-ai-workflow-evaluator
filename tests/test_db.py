"""Tests for SQLite persistence."""

import sqlite3

from src.db import init_db, save_full_run
from src.evaluator import evaluate_ai_output
from src.mock_llm import generate_mock_ai_output
from src.schemas import CaseInput, Category, CustomerType, Department, Priority


def _sample_case() -> CaseInput:
    return CaseInput(
        case_id="CASE-DB-001",
        customer_type=CustomerType.REGULAR,
        department=Department.BILLING,
        text="Duplicate charge on invoice.",
        expected_category=Category.BILLING,
        expected_priority=Priority.MEDIUM,
        expected_escalation=False,
    )


def test_init_db_creates_tables(tmp_path):
    db_path = str(tmp_path / "test.db")
    init_db(db_path)

    with sqlite3.connect(db_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert "cases" in tables
    assert "ai_outputs" in tables
    assert "evaluations" in tables


def test_save_full_run_inserts_rows(tmp_path):
    db_path = str(tmp_path / "test.db")
    case = _sample_case()
    output = generate_mock_ai_output(case)
    evaluation = evaluate_ai_output(case, output)

    save_full_run(case, output, evaluation, db_path=db_path)

    with sqlite3.connect(db_path) as connection:
        cases_count = connection.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
        outputs_count = connection.execute(
            "SELECT COUNT(*) FROM ai_outputs"
        ).fetchone()[0]
        evaluations_count = connection.execute(
            "SELECT COUNT(*) FROM evaluations"
        ).fetchone()[0]

    assert cases_count == 1
    assert outputs_count == 1
    assert evaluations_count == 1
