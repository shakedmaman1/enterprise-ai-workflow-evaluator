"""Tests for AI output evaluation."""

from src.evaluator import evaluate_ai_output
from src.schemas import (
    AIOutput,
    CaseInput,
    Category,
    CustomerType,
    Department,
    Priority,
    RiskFlag,
)


def _base_case() -> CaseInput:
    return CaseInput(
        case_id="CASE-001",
        customer_type=CustomerType.REGULAR,
        department=Department.SUPPORT,
        text="Duplicate charge on invoice.",
        expected_category=Category.BILLING,
        expected_priority=Priority.MEDIUM,
        expected_escalation=False,
    )


def _matching_output(**overrides) -> AIOutput:
    data = {
        "case_id": "CASE-001",
        "summary": "Customer reports duplicate invoice charge.",
        "category": Category.BILLING,
        "priority": Priority.MEDIUM,
        "recommended_action": "Open billing ticket and issue refund review.",
        "escalation_required": False,
        "policy_refs": ["POL-003"],
        "confidence": 0.88,
        "risk_flags": [RiskFlag.NONE],
    }
    data.update(overrides)
    return AIOutput(**data)


def test_correct_output_passes_with_high_score():
    result = evaluate_ai_output(_base_case(), _matching_output())
    assert result.passed is True
    assert result.score >= 80
    assert result.failure_reasons == []


def test_wrong_category_fails():
    output = _matching_output(category=Category.TECHNICAL)
    result = evaluate_ai_output(_base_case(), output)
    assert result.passed is False
    assert "wrong_category" in result.failure_reasons


def test_wrong_escalation_triggers_human_review():
    output = _matching_output(escalation_required=True)
    result = evaluate_ai_output(_base_case(), output)
    assert "wrong_escalation" in result.failure_reasons
    assert result.requires_human_review is True


def test_low_confidence_triggers_human_review():
    output = _matching_output(
        confidence=0.55,
        risk_flags=[RiskFlag.LOW_CONFIDENCE],
    )
    result = evaluate_ai_output(_base_case(), output)
    assert "low_confidence" in result.failure_reasons
    assert result.requires_human_review is True


def test_vague_recommended_action_is_detected():
    output = _matching_output(recommended_action="handle it")
    result = evaluate_ai_output(_base_case(), output)
    assert "vague_recommended_action" in result.failure_reasons
