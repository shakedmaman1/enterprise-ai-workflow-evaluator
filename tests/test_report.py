"""Tests for report generation."""

from pathlib import Path

from src.db import save_full_run
from src.evaluator import evaluate_ai_output
from src.mock_llm import generate_mock_ai_output
from src.report import generate_evaluation_report, generate_evaluation_summary
from src.schemas import CaseInput, Category, CustomerType, Department, Priority


def _sample_case() -> CaseInput:
    return CaseInput(
        case_id="CASE-RPT-001",
        customer_type=CustomerType.VIP,
        department=Department.TECHNICAL,
        text="Dashboard is slow and this is the second technical issue this month.",
        expected_category=Category.TECHNICAL,
        expected_priority=Priority.HIGH,
        expected_escalation=True,
    )


def test_report_generation_creates_files(tmp_path):
    db_path = str(tmp_path / "test.db")
    csv_path = str(tmp_path / "evaluation_report.csv")
    summary_path = str(tmp_path / "evaluation_summary.md")

    case = _sample_case()
    output = generate_mock_ai_output(case)
    evaluation = evaluate_ai_output(case, output)
    save_full_run(case, output, evaluation, db_path=db_path)

    generated_csv = generate_evaluation_report(db_path=db_path, output_path=csv_path)
    generated_summary = generate_evaluation_summary(
        db_path=db_path, output_path=summary_path
    )

    assert Path(generated_csv).exists()
    assert Path(generated_summary).exists()

    summary_text = Path(generated_summary).read_text(encoding="utf-8")
    assert "Total cases" in summary_text
    assert "Pass rate" in summary_text
