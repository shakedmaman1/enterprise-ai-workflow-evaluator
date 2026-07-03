"""Tests for Pydantic schema validation."""

import pytest
from pydantic import ValidationError

from src.schemas import (
    AIOutput,
    CaseInput,
    Category,
    CustomerType,
    Department,
    Priority,
    RiskFlag,
)


def _valid_case_input() -> CaseInput:
    return CaseInput(
        case_id="CASE-001",
        customer_type=CustomerType.REGULAR,
        department=Department.SUPPORT,
        text="Duplicate charge on invoice.",
        expected_category=Category.BILLING,
        expected_priority=Priority.MEDIUM,
        expected_escalation=False,
    )


def _valid_ai_output() -> AIOutput:
    return AIOutput(
        case_id="CASE-001",
        summary="Customer reports duplicate invoice charge.",
        category=Category.BILLING,
        priority=Priority.MEDIUM,
        recommended_action="Open billing ticket and issue refund review.",
        escalation_required=False,
        policy_refs=["POL-003"],
        confidence=0.88,
        risk_flags=[RiskFlag.NONE],
    )


def test_valid_case_input_is_accepted():
    case = _valid_case_input()
    assert case.case_id == "CASE-001"
    assert case.expected_category == Category.BILLING


def test_empty_case_id_is_rejected():
    with pytest.raises(ValidationError):
        CaseInput(
            case_id="   ",
            customer_type=CustomerType.REGULAR,
            department=Department.SUPPORT,
            text="Some text",
            expected_category=Category.BILLING,
            expected_priority=Priority.MEDIUM,
            expected_escalation=False,
        )


def test_ai_output_rejects_confidence_above_one():
    with pytest.raises(ValidationError):
        AIOutput(
            case_id="CASE-001",
            summary="Short summary.",
            category=Category.BILLING,
            priority=Priority.MEDIUM,
            recommended_action="Open billing ticket and issue refund review.",
            escalation_required=False,
            policy_refs=["POL-003"],
            confidence=1.5,
            risk_flags=[RiskFlag.NONE],
        )


def test_ai_output_rejects_summary_longer_than_thirty_words():
    long_summary = " ".join(["word"] * 31)
    with pytest.raises(ValidationError):
        AIOutput(
            case_id="CASE-001",
            summary=long_summary,
            category=Category.BILLING,
            priority=Priority.MEDIUM,
            recommended_action="Open billing ticket and issue refund review.",
            escalation_required=False,
            policy_refs=["POL-003"],
            confidence=0.8,
            risk_flags=[RiskFlag.NONE],
        )


def test_ai_output_rejects_invalid_policy_ref():
    with pytest.raises(ValidationError):
        AIOutput(
            case_id="CASE-001",
            summary="Short summary.",
            category=Category.BILLING,
            priority=Priority.MEDIUM,
            recommended_action="Open billing ticket and issue refund review.",
            escalation_required=False,
            policy_refs=["FAKE-POLICY"],
            confidence=0.8,
            risk_flags=[RiskFlag.NONE],
        )


def test_ai_output_rejects_none_with_other_risk_flags():
    with pytest.raises(ValidationError):
        AIOutput(
            case_id="CASE-001",
            summary="Short summary.",
            category=Category.BILLING,
            priority=Priority.MEDIUM,
            recommended_action="Open billing ticket and issue refund review.",
            escalation_required=False,
            policy_refs=["POL-003"],
            confidence=0.8,
            risk_flags=[RiskFlag.NONE, RiskFlag.LOW_CONFIDENCE],
        )


def test_valid_ai_output_is_accepted():
    output = _valid_ai_output()
    assert output.confidence == 0.88
