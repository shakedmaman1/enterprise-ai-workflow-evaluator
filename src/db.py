"""SQLite persistence layer for cases, AI outputs, and evaluations."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from src.config import PROJECT_ROOT, get_database_path
from src.schemas import AIOutput, CaseInput, EvaluationResult

CREATE_CASES_TABLE = """
CREATE TABLE IF NOT EXISTS cases (
    case_id TEXT PRIMARY KEY,
    customer_type TEXT NOT NULL,
    department TEXT NOT NULL,
    text TEXT NOT NULL,
    expected_category TEXT NOT NULL,
    expected_priority TEXT NOT NULL,
    expected_escalation INTEGER NOT NULL,
    created_at TEXT NOT NULL
)
"""

CREATE_AI_OUTPUTS_TABLE = """
CREATE TABLE IF NOT EXISTS ai_outputs (
    case_id TEXT PRIMARY KEY,
    summary TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    escalation_required INTEGER NOT NULL,
    policy_refs_json TEXT NOT NULL,
    confidence REAL NOT NULL,
    risk_flags_json TEXT NOT NULL,
    created_at TEXT NOT NULL
)
"""

CREATE_EVALUATIONS_TABLE = """
CREATE TABLE IF NOT EXISTS evaluations (
    case_id TEXT PRIMARY KEY,
    passed INTEGER NOT NULL,
    score INTEGER NOT NULL,
    failure_reasons_json TEXT NOT NULL,
    improvement_note TEXT NOT NULL,
    requires_human_review INTEGER NOT NULL,
    created_at TEXT NOT NULL
)
"""


def _resolve_db_path(db_path: str | None) -> Path:
    """Resolve the database path relative to the project root when needed."""
    path = Path(db_path or get_database_path())
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


def _utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO format."""
    return datetime.now(timezone.utc).isoformat()


def _bool_to_int(value: bool) -> int:
    """Convert a boolean to a SQLite-friendly integer."""
    return 1 if value else 0


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Return a SQLite connection to the workflow evaluator database."""
    resolved_path = _resolve_db_path(db_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(resolved_path)


def init_db(db_path: str | None = None) -> str:
    """Create the database and tables if they do not already exist."""
    resolved_path = _resolve_db_path(db_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)

    with get_connection(str(resolved_path)) as connection:
        connection.execute(CREATE_CASES_TABLE)
        connection.execute(CREATE_AI_OUTPUTS_TABLE)
        connection.execute(CREATE_EVALUATIONS_TABLE)
        connection.commit()

    return str(resolved_path)


def save_case(case: CaseInput, db_path: str | None = None) -> None:
    """Save or replace an original input case."""
    with get_connection(db_path) as connection:
        connection.execute(
            """
            INSERT OR REPLACE INTO cases (
                case_id,
                customer_type,
                department,
                text,
                expected_category,
                expected_priority,
                expected_escalation,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                case.case_id,
                case.customer_type.value,
                case.department.value,
                case.text,
                case.expected_category.value,
                case.expected_priority.value,
                _bool_to_int(case.expected_escalation),
                _utc_now_iso(),
            ),
        )
        connection.commit()


def save_ai_output(output: AIOutput, db_path: str | None = None) -> None:
    """Save or replace an AI output record."""
    with get_connection(db_path) as connection:
        connection.execute(
            """
            INSERT OR REPLACE INTO ai_outputs (
                case_id,
                summary,
                category,
                priority,
                recommended_action,
                escalation_required,
                policy_refs_json,
                confidence,
                risk_flags_json,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                output.case_id,
                output.summary,
                output.category.value,
                output.priority.value,
                output.recommended_action,
                _bool_to_int(output.escalation_required),
                json.dumps(output.policy_refs),
                output.confidence,
                json.dumps([flag.value for flag in output.risk_flags]),
                _utc_now_iso(),
            ),
        )
        connection.commit()


def save_evaluation(result: EvaluationResult, db_path: str | None = None) -> None:
    """Save or replace an evaluation result."""
    with get_connection(db_path) as connection:
        connection.execute(
            """
            INSERT OR REPLACE INTO evaluations (
                case_id,
                passed,
                score,
                failure_reasons_json,
                improvement_note,
                requires_human_review,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result.case_id,
                _bool_to_int(result.passed),
                result.score,
                json.dumps(result.failure_reasons),
                result.improvement_note,
                _bool_to_int(result.requires_human_review),
                _utc_now_iso(),
            ),
        )
        connection.commit()


def save_full_run(
    case: CaseInput,
    output: AIOutput,
    evaluation: EvaluationResult,
    db_path: str | None = None,
) -> None:
    """Initialize the database and save a complete case run."""
    init_db(db_path)
    save_case(case, db_path)
    save_ai_output(output, db_path)
    save_evaluation(evaluation, db_path)
