"""Streamlit dashboard for the Enterprise AI Workflow Evaluator."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.main import run_workflow
from src.report import load_evaluation_data

st.set_page_config(
    page_title="Enterprise AI Workflow Evaluator",
    page_icon="📊",
    layout="wide",
)

st.title("Enterprise AI Workflow Evaluator")
st.markdown(
    """
This dashboard runs the enterprise AI workflow on synthetic support cases:
classify each case, evaluate AI output quality, log results to SQLite,
and generate CSV and Markdown reports.

**Default mode is mock** — no OpenAI API key required.
"""
)

with st.sidebar:
    st.header("Controls")
    mode = st.selectbox(
        "LLM mode",
        options=["mock", "auto", "real"],
        index=0,
        help="Use mock for safe demos without an API key.",
    )
    limit = st.number_input(
        "Case limit",
        min_value=1,
        max_value=40,
        value=40,
        step=1,
        help="Number of cases to process from data/cases.csv.",
    )
    show_failures = st.checkbox(
        "Show failures in workflow log",
        value=False,
        help="Print failed case details to the server log.",
    )
    run_clicked = st.button("Run Workflow", type="primary", use_container_width=True)

if run_clicked:
    with st.spinner("Running workflow..."):
        try:
            result = run_workflow(
                mode=mode,
                limit=int(limit),
                show_failures=show_failures,
            )
            report_df = load_evaluation_data()
            st.session_state["workflow_result"] = result
            st.session_state["report_df"] = report_df
            st.success("Workflow completed successfully.")
        except Exception as exc:
            st.error(f"Workflow failed: {exc}")

if "workflow_result" in st.session_state and "report_df" in st.session_state:
    result = st.session_state["workflow_result"]
    report_df = st.session_state["report_df"]

    st.subheader("Run Summary")
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    col1.metric("Total cases", result["total_loaded"])
    col2.metric("Processed", result["successfully_processed"])
    col3.metric("Errors", result["errors"])
    col4.metric("Passed", result["passed_evaluations"])
    col5.metric("Failed", result["failed_evaluations"])
    col6.metric("Pass rate", f"{result['pass_rate'] * 100:.1f}%")

    avg_score = float(report_df["score"].mean())
    human_review_count = int(report_df["requires_human_review"].sum())

    st.markdown(
        f"**Average score:** {avg_score:.1f} &nbsp;|&nbsp; "
        f"**Human review required:** {human_review_count}"
    )

    csv_path = Path(result["csv_report_path"])
    summary_path = Path(result["summary_report_path"])

    download_col1, download_col2 = st.columns(2)
    with download_col1:
        if csv_path.exists():
            st.download_button(
                label="Download evaluation_report.csv",
                data=csv_path.read_text(encoding="utf-8"),
                file_name="evaluation_report.csv",
                mime="text/csv",
                use_container_width=True,
            )
    with download_col2:
        if summary_path.exists():
            st.download_button(
                label="Download evaluation_summary.md",
                data=summary_path.read_text(encoding="utf-8"),
                file_name="evaluation_summary.md",
                mime="text/markdown",
                use_container_width=True,
            )

    st.subheader("Full Results")
    st.dataframe(report_df, use_container_width=True)

    failed_df = report_df[~report_df["passed"]]
    st.subheader("Failed Cases")
    if failed_df.empty:
        st.info("No failed evaluations in this run.")
    else:
        display_cols = [
            "case_id",
            "expected_category",
            "ai_category",
            "expected_priority",
            "ai_priority",
            "score",
            "failure_reasons_json",
            "improvement_note",
            "requires_human_review",
        ]
        st.dataframe(failed_df[display_cols], use_container_width=True)

else:
    st.info("Configure options in the sidebar and click **Run Workflow** to begin.")
