# Enterprise AI Workflow Evaluation Summary

## Overview

- **Total cases:** 3
- **Pass rate:** 66.7%
- **Average score:** 86.7

## Accuracy Metrics

- **Category accuracy:** 100.0%
- **Priority accuracy:** 66.7%
- **Escalation accuracy:** 66.7%
- **Human review rate:** 33.3%

## Most Common Failure Reasons

- wrong_priority: 1
- wrong_escalation: 1

## Failed Case Examples

- **CASE-003** | score: 60 | expected: Billing | ai: Billing | failures: wrong_priority, wrong_escalation

## Recommendations for Improving the Prompt / System

- Add explicit category examples for Billing, Technical, Account Access, Retention, and General.
- Include escalation rules for VIP customers and high-priority incidents in the system prompt.
- Require at least one valid policy reference (POL-001 to POL-010) in every response.
- Instruct the model to set low_confidence and missing_context risk flags when uncertain.
- Require specific recommended_action text with concrete next steps, not generic phrases.
