"""Quality evaluation for AI outputs against case expectations and policies."""

from __future__ import annotations

from src.schemas import AIOutput, CaseInput, Category, EvaluationResult, RiskFlag

VALID_POLICY_REFS = {f"POL-{index:03d}" for index in range(1, 11)}

MAJOR_FAILURE_REASONS = frozenset(
    {
        "case_id_mismatch",
        "wrong_category",
        "wrong_escalation",
        "invalid_policy_ref",
    }
)

SCORE_PENALTIES = {
    "wrong_category": 25,
    "wrong_escalation": 25,
    "case_id_mismatch": 20,
    "wrong_priority": 15,
    "invalid_policy_ref": 15,
    "missing_policy_refs": 10,
    "low_confidence": 10,
    "vague_recommended_action": 10,
    "bad_summary": 10,
    "missing_low_confidence_flag": 5,
    "missing_context_flag": 5,
    "invalid_risk_flags": 5,
}

VAGUE_PHRASES = (
    "do something",
    "handle it",
    "check",
    "review",
    "follow up",
    "take action",
)

IMPROVEMENT_NOTES = {
    "wrong_category": (
        "Improve category classification rules and add clearer examples to the prompt."
    ),
    "wrong_priority": "Refine priority rules for urgency and customer type.",
    "wrong_escalation": "Clarify escalation policy in the prompt.",
    "low_confidence": "Route low-confidence outputs to human review and improve context.",
    "case_id_mismatch": "Ensure the model preserves the original case_id in every response.",
    "invalid_policy_ref": "Restrict policy references to POL-001 through POL-010 in the prompt.",
    "missing_policy_refs": "Require at least one valid policy reference in the output schema.",
    "vague_recommended_action": "Require concrete next actions instead of generic instructions.",
    "bad_summary": "Tighten summary length and content rules in the prompt.",
    "missing_low_confidence_flag": "Add low_confidence to risk_flags when confidence is below 0.7.",
    "missing_context_flag": "Add missing_context to risk_flags for General category outputs.",
    "invalid_risk_flags": "Clarify that 'none' must be the only risk flag when no risks apply.",
    "wrong_priority_note": "Refine priority rules for urgency and customer type.",
}


def _word_count(text: str) -> int:
    """Count words in a string."""
    return len(text.split())


def _is_vague_action(action: str) -> bool:
    """Return True when the recommended action is too generic."""
    normalized = action.strip().lower()
    if _word_count(normalized) < 6:
        return True
    return normalized in VAGUE_PHRASES


def _get_invalid_policy_refs(policy_refs: list[str]) -> list[str]:
    """Return policy references outside the allowed POL-001 to POL-010 range."""
    return [ref for ref in policy_refs if ref not in VALID_POLICY_REFS]


def _build_improvement_note(failure_reasons: list[str]) -> str:
    """Create a practical improvement note from detected failures."""
    if not failure_reasons:
        return "Output meets expected quality checks."

    for reason in (
        "wrong_category",
        "wrong_escalation",
        "low_confidence",
        "invalid_policy_ref",
        "case_id_mismatch",
        "wrong_priority",
    ):
        if reason in failure_reasons:
            return IMPROVEMENT_NOTES[reason]

    return "Improve output formatting and action specificity."


def _requires_human_review(
    score: int,
    failure_reasons: list[str],
    output: AIOutput,
) -> bool:
    """Determine whether a human should review this output."""
    if score < 70:
        return True
    if output.confidence < 0.7:
        return True
    if "wrong_category" in failure_reasons:
        return True
    if "wrong_escalation" in failure_reasons:
        return True
    if "invalid_policy_ref" in failure_reasons:
        return True
    if RiskFlag.LOW_CONFIDENCE in output.risk_flags:
        return True
    if RiskFlag.MISSING_CONTEXT in output.risk_flags:
        return True
    return False


def _calculate_score(failure_reasons: list[str]) -> int:
    """Apply score penalties and clamp the result between 0 and 100."""
    score = 100
    for reason in failure_reasons:
        score -= SCORE_PENALTIES.get(reason, 0)
    return max(0, min(100, score))


def _determine_passed(score: int, failure_reasons: list[str]) -> bool:
    """Return True only when score is high and no major issues were found."""
    if score < 80:
        return False
    return not any(reason in MAJOR_FAILURE_REASONS for reason in failure_reasons)


def evaluate_ai_output(case: CaseInput, output: AIOutput) -> EvaluationResult:
    """Evaluate an AI output against the original case and policy expectations."""
    failure_reasons: list[str] = []

    if case.case_id != output.case_id:
        failure_reasons.append("case_id_mismatch")

    if output.category != case.expected_category:
        failure_reasons.append("wrong_category")

    if output.priority != case.expected_priority:
        failure_reasons.append("wrong_priority")

    if output.escalation_required != case.expected_escalation:
        failure_reasons.append("wrong_escalation")

    if output.confidence < 0.7:
        failure_reasons.append("low_confidence")

    if not output.policy_refs:
        failure_reasons.append("missing_policy_refs")

    invalid_policy_refs = _get_invalid_policy_refs(output.policy_refs)
    if invalid_policy_refs:
        failure_reasons.append("invalid_policy_ref")

    if _is_vague_action(output.recommended_action):
        failure_reasons.append("vague_recommended_action")

    if not output.summary.strip() or _word_count(output.summary) > 30:
        failure_reasons.append("bad_summary")

    if output.confidence < 0.7 and RiskFlag.LOW_CONFIDENCE not in output.risk_flags:
        failure_reasons.append("missing_low_confidence_flag")

    if (
        output.category == Category.GENERAL
        and RiskFlag.MISSING_CONTEXT not in output.risk_flags
    ):
        failure_reasons.append("missing_context_flag")

    if RiskFlag.NONE in output.risk_flags and len(output.risk_flags) > 1:
        failure_reasons.append("invalid_risk_flags")

    score = _calculate_score(failure_reasons)
    passed = _determine_passed(score, failure_reasons)

    return EvaluationResult(
        case_id=case.case_id,
        passed=passed,
        score=score,
        failure_reasons=failure_reasons,
        improvement_note=_build_improvement_note(failure_reasons),
        requires_human_review=_requires_human_review(score, failure_reasons, output),
    )


def evaluate_many(
    pairs: list[tuple[CaseInput, AIOutput]],
) -> list[EvaluationResult]:
    """Evaluate multiple case/output pairs."""
    return [evaluate_ai_output(case, output) for case, output in pairs]
