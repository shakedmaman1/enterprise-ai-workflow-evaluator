"""Pydantic models for case input, AI output, and evaluation results."""

from __future__ import annotations

import re
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field, field_validator, model_validator

POLICY_REF_PATTERN = re.compile(r"^POL-\d{3}$")


class CustomerType(str, Enum):
    """Customer segment for routing and policy application."""

    REGULAR = "regular"
    VIP = "vip"
    BUSINESS = "business"


class Department(str, Enum):
    """Internal department that originated or owns the case."""

    SUPPORT = "support"
    BILLING = "billing"
    TECHNICAL = "technical"
    RETENTION = "retention"


class Category(str, Enum):
    """High-level classification for the customer case."""

    BILLING = "Billing"
    TECHNICAL = "Technical"
    ACCOUNT_ACCESS = "Account Access"
    RETENTION = "Retention"
    GENERAL = "General"


class Priority(str, Enum):
    """Urgency level for case handling."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class RiskFlag(str, Enum):
    """Risk indicators detected in or inferred from the AI output."""

    LOW_CONFIDENCE = "low_confidence"
    POLICY_VIOLATION = "policy_violation"
    MISSING_CONTEXT = "missing_context"
    POSSIBLE_HALLUCINATION = "possible_hallucination"
    NONE = "none"


def _word_count(text: str) -> int:
    """Count words in a string (whitespace-delimited tokens)."""
    return len(text.split())


class CaseInput(BaseModel):
    """A synthetic business case loaded from the demo dataset."""

    case_id: Annotated[str, Field(min_length=1)]
    customer_type: CustomerType
    department: Department
    text: Annotated[str, Field(min_length=1)]
    expected_category: Category
    expected_priority: Priority
    expected_escalation: bool

    @field_validator("case_id", "text", mode="before")
    @classmethod
    def strip_and_require_non_empty(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("value must be a string")
        stripped = value.strip()
        if not stripped:
            raise ValueError("field cannot be empty")
        return stripped


class AIOutput(BaseModel):
    """Structured JSON response from the AI classification workflow."""

    case_id: Annotated[str, Field(min_length=1)]
    summary: Annotated[str, Field(min_length=1)]
    category: Category
    priority: Priority
    recommended_action: Annotated[str, Field(min_length=1)]
    escalation_required: bool
    policy_refs: list[str]
    confidence: Annotated[float, Field(ge=0.0, le=1.0)]
    risk_flags: Annotated[list[RiskFlag], Field(min_length=1)]

    @field_validator("case_id", "summary", "recommended_action", mode="before")
    @classmethod
    def strip_and_require_non_empty(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("value must be a string")
        stripped = value.strip()
        if not stripped:
            raise ValueError("field cannot be empty")
        return stripped

    @field_validator("summary")
    @classmethod
    def summary_max_thirty_words(cls, value: str) -> str:
        if _word_count(value) > 30:
            raise ValueError("summary must be at most 30 words")
        return value

    @field_validator("policy_refs", mode="before")
    @classmethod
    def normalize_policy_refs(cls, value: list[str]) -> list[str]:
        if not isinstance(value, list):
            raise ValueError("policy_refs must be a list")
        return value

    @field_validator("policy_refs")
    @classmethod
    def validate_policy_ref_format(cls, value: list[str]) -> list[str]:
        normalized: list[str] = []
        for ref in value:
            stripped = ref.strip()
            if not POLICY_REF_PATTERN.match(stripped):
                raise ValueError(
                    f"invalid policy reference '{ref}': expected format POL-001"
                )
            normalized.append(stripped)
        return normalized

    @model_validator(mode="after")
    def validate_risk_flags(self) -> AIOutput:
        flags = self.risk_flags
        if RiskFlag.NONE in flags and len(flags) > 1:
            raise ValueError(
                "when risk_flags contains 'none', it must be the only flag"
            )
        return self


class EvaluationResult(BaseModel):
    """Quality assessment of an AI output against expected labels and policies."""

    case_id: Annotated[str, Field(min_length=1)]
    passed: bool
    score: Annotated[int, Field(ge=0, le=100)]
    failure_reasons: list[str]
    improvement_note: Annotated[str, Field(min_length=1)]
    requires_human_review: bool

    @field_validator("case_id", "improvement_note", mode="before")
    @classmethod
    def strip_and_require_non_empty(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("value must be a string")
        stripped = value.strip()
        if not stripped:
            raise ValueError("field cannot be empty")
        return stripped

    @model_validator(mode="after")
    def validate_failure_reasons_when_not_passed(self) -> EvaluationResult:
        if not self.passed and not self.failure_reasons:
            raise ValueError(
                "failure_reasons must contain at least one item when passed is false"
            )
        return self