"""Tests for deterministic mock LLM output."""

from src.mock_llm import generate_mock_ai_output
from src.schemas import AIOutput, CaseInput, Category, CustomerType, Department, Priority


def _make_case(text: str, department: Department = Department.SUPPORT) -> CaseInput:
    return CaseInput(
        case_id="CASE-TEST",
        customer_type=CustomerType.REGULAR,
        department=department,
        text=text,
        expected_category=Category.GENERAL,
        expected_priority=Priority.MEDIUM,
        expected_escalation=False,
    )


def test_generate_mock_ai_output_returns_ai_output():
    case = _make_case("I want to cancel my subscription.")
    output = generate_mock_ai_output(case)
    assert isinstance(output, AIOutput)
    assert output.case_id == "CASE-TEST"


def test_same_input_returns_same_output():
    case = _make_case("Invoice charge refund issue on billing account.")
    first = generate_mock_ai_output(case)
    second = generate_mock_ai_output(case)
    assert first.model_dump() == second.model_dump()


def test_cancellation_text_classified_as_retention():
    case = _make_case("I want to cancel my subscription and leave the service.")
    output = generate_mock_ai_output(case)
    assert output.category == Category.RETENTION


def test_billing_text_classified_as_billing():
    case = _make_case("Please refund the duplicate charge on my invoice.")
    output = generate_mock_ai_output(case)
    assert output.category == Category.BILLING


def test_login_text_classified_as_account_access():
    case = _make_case("I cannot login to my account and password reset failed.")
    output = generate_mock_ai_output(case)
    assert output.category == Category.ACCOUNT_ACCESS


def test_technical_error_text_classified_as_technical():
    case = _make_case(
        "The dashboard shows a 500 error and the app crashes after the update.",
        department=Department.TECHNICAL,
    )
    output = generate_mock_ai_output(case)
    assert output.category == Category.TECHNICAL
