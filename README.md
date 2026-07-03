# Enterprise AI Workflow Evaluator

A Python-based enterprise AI workflow simulator that classifies operational support cases, generates structured AI outputs, evaluates response quality, logs results to SQLite, and produces quality reports.

---

## Why I Built This

I built this project to demonstrate practical **Enterprise AI** skills in a small, runnable system — not just calling an LLM, but building the workflow around it:

- Prompt design and structured LLM outputs
- AI QA and evaluation logic
- Human review decisions based on confidence and policy risk
- SQL logging for auditability
- Reporting for quality analysis
- Business workflow automation with governance constraints

This is a **portfolio / demo project**, not a production deployment. It is designed to be explainable in a technical interview for a Junior AI Solutions Engineer role.

---

## Business Problem

An enterprise support organization receives customer cases across **billing**, **technical issues**, **account access**, **retention**, and **general support**.

AI can help classify cases and recommend next actions, but outputs must be **validated before use**. A real enterprise workflow needs:

- Structured JSON that downstream systems can trust
- Policy-aware recommendations (not invented rules)
- Escalation decisions for VIP and high-risk cases
- A quality layer that catches wrong classifications, low confidence, and vague actions
- Audit logging for compliance and improvement

This project simulates that workflow using **40 synthetic cases** and a **mock LLM mode** that runs without an API key.

---

## What the System Does

```
CSV cases
  → validated with Pydantic (CaseInput)
  → AI output generated (mock or optional real LLM)
  → output validated (AIOutput)
  → output evaluated against expected labels and policies
  → result stored in SQLite
  → CSV and Markdown reports generated
```

**End-to-end flow:**

1. Load cases from `data/cases.csv`
2. Generate structured AI output per case
3. Score output quality with the evaluator
4. Persist case, output, and evaluation to SQLite
5. Generate `evaluation_report.csv` and `evaluation_summary.md`

---

## Architecture

```
data/cases.csv
   ↓
CaseInput validation
   ↓
Mock/Real LLM Client
   ↓
AIOutput schema validation
   ↓
Evaluator
   ↓
SQLite logging
   ↓
CSV + Markdown reports
```

### Repository Structure

```
enterprise-ai-workflow-evaluator/
├── app.py                     # Streamlit dashboard
├── data/
│   ├── cases.csv              # 40 synthetic demo cases
│   └── policies.md            # Business rules POL-001 – POL-010
├── src/
│   ├── main.py                # CLI entry point
│   ├── schemas.py             # Pydantic models
│   ├── mock_llm.py            # Deterministic mock classifier
│   ├── llm_client.py          # Mock/real LLM routing
│   ├── evaluator.py           # Quality scoring
│   ├── db.py                  # SQLite persistence
│   ├── report.py              # CSV + Markdown reports
│   └── config.py              # Environment configuration
├── tests/                     # 24 pytest tests
└── outputs/
    ├── .gitkeep
    ├── evaluation_report.csv  # sample report included; regenerated when running the workflow
    ├── evaluation_summary.md  # sample summary included; regenerated when running the workflow
    └── workflow_evaluator.db  # generated locally, ignored by git
```

> **Note:** The SQLite database is generated locally and ignored by git. Sample CSV and Markdown reports are included in the repository so reviewers can quickly see example output; they are regenerated when running the workflow.

---

## Features

- 40 synthetic enterprise support cases
- Pydantic validation for inputs and AI outputs
- Deterministic **mock LLM mode** (no API key required)
- Optional **real LLM mode** via OpenAI SDK
- Structured AI output schema (category, priority, escalation, policies, confidence)
- Quality scoring with pass/fail and improvement notes
- Human review flagging for low-confidence or high-risk outputs
- SQLite audit logging with parameterized queries
- CSV and Markdown evaluation reports
- CLI entry point (`python -m src.main`)
- **Streamlit dashboard** (`app.py`) for running workflow demos and viewing results
- pytest test suite (24 passing tests)

---

## Tech Stack

| Technology | Purpose |
|------------|---------|
| Python 3.11+ | Core language |
| Pydantic v2 | Schema validation |
| SQLite (`sqlite3`) | Audit logging |
| pandas | Report generation |
| Streamlit | Interactive dashboard |
| pytest | Automated tests |
| python-dotenv | Environment configuration |
| OpenAI SDK | Optional real LLM integration |
| argparse | CLI |

---

## How to Run

### Setup

```powershell
cd enterprise-ai-workflow-evaluator

python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
```

> Default `.env` uses `MOCK_MODE=true` — no API key needed for demos.

### Run the full workflow (CLI, mock mode)

```powershell
python -m src.main --mode mock
```

### Run the Streamlit dashboard

```powershell
streamlit run app.py
```

This opens a local browser dashboard where you can run the workflow, view metrics and result tables, and download reports — useful for live demos and interviews.

**Windows / PATH fallback:**

```powershell
python -m streamlit run app.py
```

> Use the fallback if `streamlit` is not recognized on PATH. The same applies to `pip` — use `python -m pip` instead.

### Other useful commands

```powershell
# Process only 5 cases
python -m src.main --mode mock --limit 5

# Show failed case details
python -m src.main --mode mock --show-failures

# Run tests
python -m pytest
```

### Optional real LLM mode

Set in `.env`:

```
MOCK_MODE=false
OPENAI_API_KEY=your_key_here
```

Then run:

```powershell
python -m src.main --mode real
```

If the API call fails, the system falls back to mock output safely without crashing the full run.

---

## Example Output

After running the full mock workflow on all 40 cases:

```
Total cases loaded: 40
Successfully processed: 40
Errors: 0
Passed evaluations: 19
Failed evaluations: 21
Pass rate: 47.5%
```

**What this means:** The 47.5% pass rate is a **baseline mock-model result**. The goal of this project is not to fake perfect AI performance. It is to show that the system can **detect AI quality issues**, log them, and generate **improvement recommendations** — the same pattern used in real enterprise AI QA workflows.

---

## Example AI Output

```json
{
  "case_id": "CASE-002",
  "summary": "VIP customer reports repeated dashboard performance issues this month.",
  "category": "Technical",
  "priority": "High",
  "recommended_action": "Open a technical investigation and provide the customer with a status update.",
  "escalation_required": true,
  "policy_refs": ["POL-001", "POL-006", "POL-007", "POL-008"],
  "confidence": 0.9,
  "risk_flags": ["none"]
}
```

---

## Evaluation Logic

The evaluator compares each `AIOutput` against the original `CaseInput` and business expectations. It checks:

| Check | What it catches |
|-------|-----------------|
| Category correctness | Wrong classification vs. expected label |
| Priority correctness | Mismatched urgency level |
| Escalation correctness | Missing or incorrect escalation decision |
| Confidence | Scores below 0.7 trigger review flags |
| Policy references | Missing, invalid, or out-of-range policy IDs |
| Recommended action quality | Vague or too-short next steps |
| Summary quality | Empty or over 30 words |
| Risk flag consistency | Missing `low_confidence` / `missing_context` flags |
| Human review need | Triggered by score, confidence, or major failures |

Each case receives a **score (0–100)**, **pass/fail**, **failure reasons**, and an **improvement note** for prompt tuning.

---

## Reports

After each run, two files are generated in `outputs/`:

### `evaluation_report.csv`

Row-level detail for every case: expected vs. actual category, priority, escalation, confidence, failure reasons, and human review flag. Useful for spreadsheet analysis.

### `evaluation_summary.md`

Executive-style summary with:

- Total cases and pass rate
- Category, priority, and escalation accuracy
- Most common failure reasons
- Failed case examples
- Recommendations for improving the prompt/system

---

## Tests

The project includes **24 passing pytest tests** covering:

- Schema validation (`test_schemas.py`)
- Mock LLM behavior and classification (`test_mock_llm.py`)
- Evaluator scoring logic (`test_evaluator.py`)
- SQLite persistence (`test_db.py`)
- Report generation (`test_report.py`)
- CLI case loading and workflow (`test_main.py`)

```powershell
python -m pytest
```

Expected: `24 passed`

---

## What I Learned

- How to **validate LLM outputs with Pydantic** before trusting or storing them
- How to design **AI QA rules** that map business policies to measurable failure reasons
- How to build a **mock LLM mode** for safe, deterministic demos without an API key
- How to **log AI decisions to SQLite** for auditability and downstream reporting
- How to turn business rules into **evaluation logic** with scoring, pass/fail, and human review triggers
- How to structure an enterprise AI workflow as **separate, testable modules** (schemas, client, evaluator, db, report, CLI, dashboard)

---

## Future Improvements

- Improve the **Streamlit dashboard** with charts, filters, and case-level drill-down
- Add **real LLM vs. mock comparison** for prompt tuning
- Improve prompts based on failure analysis from evaluation reports
- Add **RAG over policy documents** (`data/policies.md`) for richer context
- Add **cost and usage tracking** for real LLM calls
- Add **role-based views** (support agent vs. QA reviewer vs. manager)

---

## Interview Demo (2 Minutes)

1. **Run a quick workflow (CLI or dashboard):**
   ```powershell
   python -m src.main --mode mock --limit 5
   ```
   Or open the dashboard: `streamlit run app.py`

2. **Show the terminal summary or dashboard metrics** — cases processed, pass rate, report paths.

3. **Open `outputs/evaluation_summary.md`** — walk through pass rate, accuracy metrics, and failure reasons.

4. **Explain one failed case** — e.g. wrong category or escalation, and how the evaluator caught it.

5. **Show tests passing:**
   ```powershell
   python -m pytest -q
   ```

---

## Resume Bullet

> Built an enterprise AI workflow evaluator using Python, SQLite, Pydantic, structured LLM-style outputs, prompt design, and AI QA checks to classify operational cases, recommend next actions, validate model responses against business rules, trigger human review, and generate evaluation reports.

---

## Security Notes

- API keys are loaded from `.env` only — never hardcoded
- `.env` is excluded from git via `.gitignore`
- All data is synthetic — no real customer information
- AI is read-only: it does not execute SQL or modify customer records
- All model outputs are validated before persistence

---

## License

MIT — portfolio / educational use.
