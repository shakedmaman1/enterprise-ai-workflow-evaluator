"""CLI entry point for the Enterprise AI Workflow Evaluator."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from src.config import PROJECT_ROOT
from src.db import save_full_run
from src.evaluator import evaluate_ai_output
from src.llm_client import generate_ai_output
from src.report import generate_reports
from src.schemas import CaseInput, Category, CustomerType, Department, Priority


def _resolve_path(path: str | Path) -> Path:
    """Resolve a path relative to the project root when needed."""
    resolved = Path(path)
    if not resolved.is_absolute():
        resolved = PROJECT_ROOT / resolved
    return resolved


def _parse_expected_escalation(value: str) -> bool:
    """Parse expected_escalation values from CSV into booleans."""
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no"}:
        return False
    raise ValueError(f"invalid expected_escalation value: {value}")


def _read_case_rows(resolved_path: Path) -> list[dict[str, str]]:
    """Read CSV rows, supporting common UTF-8 and UTF-16 encodings."""
    for encoding in ("utf-8-sig", "utf-16", "utf-16-le"):
        try:
            with resolved_path.open("r", encoding=encoding, newline="") as handle:
                rows = list(csv.DictReader(handle))
            if rows and "case_id" in rows[0]:
                return rows
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise ValueError(f"Unable to read cases CSV: {resolved_path}")


def load_cases(csv_path: str | Path) -> list[CaseInput]:
    """Load and validate cases from a CSV file."""
    resolved_path = _resolve_path(csv_path)
    if not resolved_path.exists():
        raise FileNotFoundError(f"Cases file not found: {resolved_path}")

    cases: list[CaseInput] = []
    for row in _read_case_rows(resolved_path):
        cases.append(
            CaseInput(
                case_id=row["case_id"],
                customer_type=CustomerType(row["customer_type"]),
                department=Department(row["department"]),
                text=row["text"],
                expected_category=Category(row["expected_category"]),
                expected_priority=Priority(row["expected_priority"]),
                expected_escalation=_parse_expected_escalation(
                    row["expected_escalation"]
                ),
            )
        )
    return cases


def run_workflow(
    mode: str = "mock",
    input_path: str | Path = "data/cases.csv",
    limit: int | None = None,
    show_failures: bool = False,
) -> dict:
    """Run the full case processing, evaluation, persistence, and reporting workflow."""
    cases = load_cases(input_path)
    if limit is not None:
        cases = cases[:limit]

    total_loaded = len(cases)
    successfully_processed = 0
    errors = 0
    passed_evaluations = 0
    failed_evaluations = 0
    failure_details: list[dict[str, object]] = []

    for case in cases:
        print(f"Processing {case.case_id}...")
        try:
            output = generate_ai_output(case, mode=mode)
            evaluation = evaluate_ai_output(case, output)
            save_full_run(case, output, evaluation)

            successfully_processed += 1
            if evaluation.passed:
                passed_evaluations += 1
            else:
                failed_evaluations += 1
                failure_details.append(
                    {
                        "case_id": case.case_id,
                        "failure_reasons": evaluation.failure_reasons,
                        "score": evaluation.score,
                    }
                )
        except Exception as exc:
            errors += 1
            print(f"  Error processing {case.case_id}: {exc}")

    if successfully_processed == 0:
        raise ValueError(
            "No cases were processed successfully. Reports were not generated."
        )

    csv_report_path, summary_report_path = generate_reports()

    pass_rate = passed_evaluations / successfully_processed
    summary = {
        "total_loaded": total_loaded,
        "successfully_processed": successfully_processed,
        "errors": errors,
        "passed_evaluations": passed_evaluations,
        "failed_evaluations": failed_evaluations,
        "pass_rate": pass_rate,
        "csv_report_path": csv_report_path,
        "summary_report_path": summary_report_path,
        "failure_details": failure_details,
    }

    print("\nWorkflow complete")
    print(f"Total cases loaded: {total_loaded}")
    print(f"Successfully processed: {successfully_processed}")
    print(f"Errors: {errors}")
    print(f"Passed evaluations: {passed_evaluations}")
    print(f"Failed evaluations: {failed_evaluations}")
    print(f"Pass rate: {pass_rate * 100:.1f}%")
    print(f"CSV report: {csv_report_path}")
    print(f"Summary report: {summary_report_path}")

    if show_failures and failure_details:
        print("\nFailed cases:")
        for detail in failure_details:
            reasons = ", ".join(detail["failure_reasons"]) or "none"
            print(
                f"- {detail['case_id']} | score: {detail['score']} | "
                f"reasons: {reasons}"
            )
    elif show_failures:
        print("\nNo failed evaluations.")

    return summary


def main() -> None:
    """Parse CLI arguments and run the workflow."""
    parser = argparse.ArgumentParser(
        description="Enterprise AI Workflow Evaluator - classify, evaluate, and report."
    )
    parser.add_argument(
        "--mode",
        choices=["mock", "real", "auto"],
        default="mock",
        help="LLM mode: mock (default), real, or auto based on MOCK_MODE.",
    )
    parser.add_argument(
        "--input",
        default="data/cases.csv",
        help="Path to the input cases CSV file.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Process only the first N cases.",
    )
    parser.add_argument(
        "--show-failures",
        action="store_true",
        help="Print failed case IDs and failure reasons.",
    )
    args = parser.parse_args()
    run_workflow(
        mode=args.mode,
        input_path=args.input,
        limit=args.limit,
        show_failures=args.show_failures,
    )


if __name__ == "__main__":
    main()
