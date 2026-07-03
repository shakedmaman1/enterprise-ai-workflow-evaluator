"""LLM client layer for mock and real AI output generation."""

from __future__ import annotations

import json

from pydantic import ValidationError

from src.config import get_mock_mode, get_openai_api_key, get_openai_model
from src.mock_llm import generate_mock_ai_output
from src.schemas import AIOutput, CaseInput, Category, Priority, RiskFlag

VALID_MODES = frozenset({"mock", "real", "auto"})
FALLBACK_WARNING = "Warning: real LLM call failed. Falling back to mock output."


def _build_prompt(case: CaseInput) -> str:
    """Build the enterprise classification prompt for the real LLM."""
    categories = ", ".join(category.value for category in Category)
    priorities = ", ".join(priority.value for priority in Priority)
    risk_flags = ", ".join(flag.value for flag in RiskFlag)

    return f"""You are an enterprise customer operations AI assistant.

Classify the business case below and return JSON only.

Business task:
- Classify the case
- Recommend the next action
- Decide whether escalation is required
- Reference only valid policy IDs
- Return structured JSON matching the required schema

Allowed categories: {categories}
Allowed priorities: {priorities}
Allowed risk flags: {risk_flags}

Required JSON schema:
{{
  "case_id": "string",
  "summary": "string, max 30 words",
  "category": "Billing | Technical | Account Access | Retention | General",
  "priority": "Low | Medium | High | Critical",
  "recommended_action": "string",
  "escalation_required": true or false,
  "policy_refs": ["POL-001", "..."],
  "confidence": number between 0 and 1,
  "risk_flags": ["low_confidence | policy_violation | missing_context | possible_hallucination | none"]
}}

Policy rules:
- Use only POL-001 through POL-010.
- Do not invent policy names or IDs.
- Provide a short, practical recommended_action.
- Do not invent customer details that are not in the case.
- If unsure, lower confidence below 0.7 and include low_confidence in risk_flags.

Case input:
- case_id: {case.case_id}
- customer_type: {case.customer_type.value}
- department: {case.department.value}
- text: {case.text}
"""


def _parse_ai_output(raw_text: str, case_id: str) -> AIOutput:
    """Parse and validate raw LLM JSON into an AIOutput model."""
    # Validation protects the system from malformed LLM responses.
    payload = json.loads(raw_text)
    if not isinstance(payload, dict):
        raise ValidationError.from_exception_data(
            "AIOutput",
            [{"type": "dict_type", "loc": (), "msg": "LLM response must be a JSON object"}],
        )
    if "case_id" not in payload:
        payload["case_id"] = case_id
    return AIOutput.model_validate(payload)


def _apply_fallback_risk_flags(output: AIOutput) -> AIOutput:
    """Mark fallback outputs so downstream evaluation can flag them."""
    flags = [flag for flag in output.risk_flags if flag is not RiskFlag.NONE]
    if RiskFlag.LOW_CONFIDENCE not in flags:
        flags.append(RiskFlag.LOW_CONFIDENCE)
    return output.model_copy(update={"risk_flags": flags})


def _fallback_to_mock(case: CaseInput) -> AIOutput:
    """Return mock output when the real LLM path fails."""
    print(FALLBACK_WARNING)
    return _apply_fallback_risk_flags(generate_mock_ai_output(case))


def _extract_response_text(response: object) -> str:
    """Extract text content from an OpenAI chat completion response."""
    choices = getattr(response, "choices", None)
    if not choices:
        raise ValueError("OpenAI response did not include choices")
    message = choices[0].message
    content = getattr(message, "content", None)
    if not content:
        raise ValueError("OpenAI response did not include message content")
    return content


def _generate_real_ai_output(case: CaseInput) -> AIOutput:
    """Call OpenAI and validate the structured response."""
    api_key = get_openai_api_key()
    if not api_key:
        raise ValueError(
            "Real mode requires OPENAI_API_KEY in .env. "
            "Set MOCK_MODE=true or use mode='mock' to run without an API key."
        )

    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=get_openai_model(),
            messages=[
                {
                    "role": "system",
                    "content": "Return valid JSON only. Do not include markdown fences.",
                },
                {"role": "user", "content": _build_prompt(case)},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        return _parse_ai_output(_extract_response_text(response), case.case_id)
    except (ValidationError, json.JSONDecodeError, ValueError, ImportError):
        return _fallback_to_mock(case)
    except Exception:
        return _fallback_to_mock(case)


def _resolve_mode(mode: str) -> str:
    """Normalize and resolve the requested LLM mode."""
    normalized = mode.strip().lower()
    if normalized not in VALID_MODES:
        raise ValueError(
            f"Invalid mode '{mode}'. Expected one of: mock, real, auto."
        )
    if normalized == "auto":
        return "mock" if get_mock_mode() else "real"
    return normalized


def generate_ai_output(case: CaseInput, mode: str = "mock") -> AIOutput:
    """Generate a validated AIOutput for a case using mock, real, or auto mode."""
    resolved_mode = _resolve_mode(mode)

    if resolved_mode == "mock":
        return generate_mock_ai_output(case)

    return _generate_real_ai_output(case)
