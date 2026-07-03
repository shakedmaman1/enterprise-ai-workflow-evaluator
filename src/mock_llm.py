"""Deterministic mock LLM for enterprise case classification without an API key."""

from __future__ import annotations

import re

from src.schemas import AIOutput, CaseInput, Category, CustomerType, Priority, RiskFlag

RETENTION_KEYWORDS = ("cancel", "cancellation", "leave", "churn", "retention")
BILLING_KEYWORDS = ("invoice", "charge", "refund", "payment", "billing", "dispute")
ACCOUNT_ACCESS_KEYWORDS = ("login", "password", "access", "locked", "account")
TECHNICAL_KEYWORDS = ("error", "bug", "crash", "outage", "slow", "latency", "dashboard", "technical")

CRITICAL_KEYWORDS = (
    "security breach",
    "data loss",
    "production outage",
    "cannot access account",
    "fraud",
    "unauthorized",
    "compromised",
    "service unavailable",
)
HIGH_KEYWORDS = ("repeated", "urgent", "major", "legal", "high amount", "second time", "third", "fourth")
ESCALATION_KEYWORDS = ("manager", "escalate", "complaint", "legal")
SECURITY_KEYWORDS = ("unauthorized", "security", "fraud", "breach", "compromised", "suspicious")
REPEATED_TECH_KEYWORDS = ("repeated", "second time", "third", "fourth", "again")

RECOMMENDED_ACTIONS = {
    Category.BILLING: "Review billing history and contact the customer with a clear resolution.",
    Category.TECHNICAL: "Open a technical investigation and provide the customer with a status update.",
    Category.ACCOUNT_ACCESS: "Verify identity and guide the customer through secure account recovery.",
    Category.RETENTION: "Route to retention specialist and offer a targeted resolution plan.",
    Category.GENERAL: "Assign to support team for manual review and clarification.",
}


def _normalize(text: str) -> str:
    return text.lower().strip()


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def _classify_category(text: str) -> tuple[Category, bool]:
    """Return category and whether a clear keyword match was found."""
    if _contains_any(text, RETENTION_KEYWORDS):
        return Category.RETENTION, True
    if _contains_any(text, BILLING_KEYWORDS):
        return Category.BILLING, True
    if _contains_any(text, ACCOUNT_ACCESS_KEYWORDS):
        return Category.ACCOUNT_ACCESS, True
    if _contains_any(text, TECHNICAL_KEYWORDS):
        return Category.TECHNICAL, True
    return Category.GENERAL, False


def _determine_priority(case: CaseInput, text: str, category: Category) -> Priority:
    if _contains_any(text, CRITICAL_KEYWORDS):
        return Priority.CRITICAL
    if case.customer_type == CustomerType.VIP and category in (
        Category.TECHNICAL,
        Category.RETENTION,
    ):
        return Priority.HIGH
    if _contains_any(text, HIGH_KEYWORDS):
        return Priority.HIGH
    if category == Category.GENERAL:
        return Priority.LOW
    if category in (Category.BILLING, Category.ACCOUNT_ACCESS, Category.RETENTION):
        return Priority.MEDIUM
    return Priority.MEDIUM


def _determine_escalation(
    case: CaseInput, text: str, category: Category, priority: Priority
) -> bool:
    if priority in (Priority.HIGH, Priority.CRITICAL):
        return True
    if case.customer_type == CustomerType.VIP and category in (
        Category.TECHNICAL,
        Category.RETENTION,
    ):
        return True
    if _contains_any(text, ESCALATION_KEYWORDS):
        return True
    return False


def _high_value_billing_dispute(text: str) -> bool:
    if "dispute" not in text and "charged" not in text:
        return False
    parsed_amounts: list[int] = []
    for token in re.findall(r"\$[\d,]+", text):
        digits = token.replace("$", "").replace(",", "")
        if digits.isdigit():
            parsed_amounts.append(int(digits))
    return any(amount >= 500 for amount in parsed_amounts) or _contains_any(
        text, ("high amount", "1,200", "2,400", "750")
    )


def _build_policy_refs(
    case: CaseInput,
    text: str,
    category: Category,
    escalation_required: bool,
    confidence: float,
) -> list[str]:
    refs: list[str] = []

    if (
        case.customer_type == CustomerType.VIP
        and category == Category.TECHNICAL
        and _contains_any(text, REPEATED_TECH_KEYWORDS)
    ):
        refs.append("POL-001")
    if category == Category.RETENTION:
        refs.append("POL-002")
    if category == Category.BILLING and _high_value_billing_dispute(text):
        refs.append("POL-003")
    if category == Category.ACCOUNT_ACCESS or _contains_any(text, SECURITY_KEYWORDS):
        refs.append("POL-004")
    if confidence < 0.7 or category == Category.GENERAL:
        refs.append("POL-005")
    refs.append("POL-006")
    if escalation_required:
        refs.append("POL-007")
    if category == Category.TECHNICAL:
        refs.append("POL-008")
    if category == Category.BILLING:
        refs.append("POL-009")
    if category == Category.GENERAL:
        refs.append("POL-010")

    # Preserve order while removing duplicates.
    return list(dict.fromkeys(refs))


def _calculate_confidence(
    category: Category, clear_keyword_match: bool, text: str
) -> float:
    confidence = 0.85
    if clear_keyword_match:
        confidence += 0.05
    if category == Category.GENERAL:
        confidence -= 0.15
    if len(text.split()) < 8:
        confidence -= 0.10
    return max(0.45, min(0.98, round(confidence, 2)))


def _build_risk_flags(confidence: float, category: Category) -> list[RiskFlag]:
    flags: list[RiskFlag] = []
    if confidence < 0.7:
        flags.append(RiskFlag.LOW_CONFIDENCE)
    if category == Category.GENERAL:
        flags.append(RiskFlag.MISSING_CONTEXT)
    if not flags:
        return [RiskFlag.NONE]
    return flags


def _build_summary(text: str) -> str:
    words = text.split()
    if len(words) <= 30:
        return text.strip()
    return " ".join(words[:30])


def generate_mock_ai_output(case: CaseInput) -> AIOutput:
    """Generate a deterministic, schema-valid AI response for a business case."""
    text = _normalize(case.text)
    category, clear_keyword_match = _classify_category(text)
    priority = _determine_priority(case, text, category)
    escalation_required = _determine_escalation(case, text, category, priority)
    confidence = _calculate_confidence(category, clear_keyword_match, text)
    policy_refs = _build_policy_refs(
        case, text, category, escalation_required, confidence
    )
    risk_flags = _build_risk_flags(confidence, category)

    return AIOutput(
        case_id=case.case_id,
        summary=_build_summary(case.text),
        category=category,
        priority=priority,
        recommended_action=RECOMMENDED_ACTIONS[category],
        escalation_required=escalation_required,
        policy_refs=policy_refs,
        confidence=confidence,
        risk_flags=risk_flags,
    )