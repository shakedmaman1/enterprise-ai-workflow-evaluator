"""Report generation from SQLite evaluation data."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path

import pandas as pd

from src.config import PROJECT_ROOT, get_database_path

EVALUATION_QUERY = """
SELECT
    c.case_id,
    c.customer_type,
    c.department,
    c.text,
    c.expected_category,
    c.expected_priority,
    c.expected_escalation,
    a.category AS ai_category,
    a.priority AS ai_priority,
    a.escalation_required AS ai_escalation_required,
    a.confidence,
    a.policy_refs_json,
    a.risk_flags_json,
    e.passed,
    e.score,
    e.failure_reasons_json,
    e.improvement_note,
    e.requires_human_review
FROM cases c
INNER JOIN ai_outputs a ON c.case_id = a.case_id
INNER JOIN evaluations e ON c.case_id = e.case_id
ORDER BY c.case_id
"""

PROMPT_RECOMMENDATIONS = [
    "Add explicit category examples for Billing, Technical, Account Access, Retention, and General.",
    "Include escalation rules for VIP customers and high-priority incidents in the system prompt.",
    "Require at least one valid policy reference (POL-001 to POL-010) in every response.",
    "Instruct the model to set low_confidence and missing_context risk flags when uncertain.",
    "Require specific recommended_action text with concrete next steps, not generic phrases.",
]


def _resolve_db_path(db_path: str | None) -> Path:
    """Resolve the SQLite database path."""
    path = Path(db_path or get_database_path())
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


def _resolve_output_path(output_path: str) -> Path:
    """Resolve an output file path relative to the project root."""
    path = Path(output_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _int_to_bool(value: object) -> bool:
    """Convert SQLite integer booleans to Python bool."""
    return bool(int(value))


def _format_percent(value: float) -> str:
    """Format a ratio as a percentage string."""
    return f"{value * 100:.1f}%"


def _parse_failure_reasons(failure_reasons_json: str) -> list[str]:
    """Parse a JSON list of failure reasons."""
    if not failure_reasons_json:
        return []
    parsed = json.loads(failure_reasons_json)
    if not isinstance(parsed, list):
        return []
    return [str(reason) for reason in parsed]


def _count_failure_reasons(df: pd.DataFrame) -> list[tuple[str, int]]:
    """Count the most common failure reasons across all evaluations."""
    counter: Counter[str] = Counter()
    for failure_reasons_json in df["failure_reasons_json"]:
        counter.update(_parse_failure_reasons(failure_reasons_json))
    return counter.most_common()


def _accuracy(series_match: pd.Series) -> float:
    """Calculate accuracy for a boolean match series."""
    if series_match.empty:
        return 0.0
    return float(series_match.mean())


def load_evaluation_data(db_path: str | None = None) -> pd.DataFrame:
    """Load joined case, AI output, and evaluation data from SQLite."""
    resolved_db_path = _resolve_db_path(db_path)
    if not resolved_db_path.exists():
        raise ValueError(
            f"No evaluation data found. Database does not exist: {resolved_db_path}"
        )

    with sqlite3.connect(resolved_db_path) as connection:
        df = pd.read_sql_query(EVALUATION_QUERY, connection)

    if df.empty:
        raise ValueError(
            "No evaluation data found. Run the workflow and save results to SQLite first."
        )

    df["expected_escalation"] = df["expected_escalation"].map(_int_to_bool)
    df["ai_escalation_required"] = df["ai_escalation_required"].map(_int_to_bool)
    df["passed"] = df["passed"].map(_int_to_bool)
    df["requires_human_review"] = df["requires_human_review"].map(_int_to_bool)

    return df


def generate_evaluation_report(
    db_path: str | None = None,
    output_path: str = "outputs/evaluation_report.csv",
) -> str:
    """Generate a CSV report from joined evaluation data."""
    df = load_evaluation_data(db_path)
    resolved_output_path = _resolve_output_path(output_path)
    df.to_csv(resolved_output_path, index=False)
    return str(resolved_output_path)


def _build_failed_case_examples(df: pd.DataFrame, limit: int = 5) -> str:
    """Build markdown examples for failed cases."""
    failed_df = df[~df["passed"]].head(limit)
    if failed_df.empty:
        return "_No failed cases in the current dataset._\n"

    lines = []
    for _, row in failed_df.iterrows():
        reasons = ", ".join(_parse_failure_reasons(row["failure_reasons_json"])) or "none"
        lines.append(
            f"- **{row['case_id']}** | score: {row['score']} | "
            f"expected: {row['expected_category']} | ai: {row['ai_category']} | "
            f"failures: {reasons}"
        )
    return "\n".join(lines) + "\n"


def _build_failure_reasons_section(df: pd.DataFrame) -> str:
    """Build markdown for the most common failure reasons."""
    common_failures = _count_failure_reasons(df)
    if not common_failures:
        return "_No failure reasons recorded._\n"

    lines = [f"- {reason}: {count}" for reason, count in common_failures]
    return "\n".join(lines) + "\n"


def generate_evaluation_summary(
    db_path: str | None = None,
    output_path: str = "outputs/evaluation_summary.md",
) -> str:
    """Generate a markdown summary report from evaluation data."""
    df = load_evaluation_data(db_path)
    resolved_output_path = _resolve_output_path(output_path)

    total_cases = len(df)
    pass_rate = _accuracy(df["passed"])
    average_score = float(df["score"].mean())
    category_accuracy = _accuracy(df["expected_category"] == df["ai_category"])
    priority_accuracy = _accuracy(df["expected_priority"] == df["ai_priority"])
    escalation_accuracy = _accuracy(
        df["expected_escalation"] == df["ai_escalation_required"]
    )
    human_review_rate = _accuracy(df["requires_human_review"])

    summary = f"""# Enterprise AI Workflow Evaluation Summary

## Overview

- **Total cases:** {total_cases}
- **Pass rate:** {_format_percent(pass_rate)}
- **Average score:** {average_score:.1f}

## Accuracy Metrics

- **Category accuracy:** {_format_percent(category_accuracy)}
- **Priority accuracy:** {_format_percent(priority_accuracy)}
- **Escalation accuracy:** {_format_percent(escalation_accuracy)}
- **Human review rate:** {_format_percent(human_review_rate)}

## Most Common Failure Reasons

{_build_failure_reasons_section(df)}
## Failed Case Examples

{_build_failed_case_examples(df)}
## Recommendations for Improving the Prompt / System

"""

    for recommendation in PROMPT_RECOMMENDATIONS:
        summary += f"- {recommendation}\n"

    resolved_output_path.write_text(summary, encoding="utf-8")
    return str(resolved_output_path)


def generate_reports(db_path: str | None = None) -> tuple[str, str]:
    """Generate both CSV and markdown evaluation reports."""
    csv_path = generate_evaluation_report(db_path=db_path)
    summary_path = generate_evaluation_summary(db_path=db_path)
    return csv_path, summary_path
