"""RAGAS evaluation page: run the evaluation and show its scores."""

import streamlit as st

from frontend import api_client as api
from frontend.api_client import APIError

METRICS = [
    ("faithfulness", "Faithfulness", "Are the answer's claims supported by the retrieved context? Low means the answer may contain unsupported statements."),
    ("answer_relevancy", "Answer relevancy", "Does the answer address the question? Low means it is off-topic or incomplete."),
    ("context_precision", "Context precision", "Are the useful passages ranked first? Low means relevant context is buried under irrelevant context."),
    ("context_recall", "Context recall", "Does the retrieved context cover what the reference answer says? Low means needed information was not retrieved."),
]
STATUS_TEXT = {
    "idle": "No run in progress",
    "running": "Evaluation running",
    "completed": "Last run completed",
    "failed": "Last run failed",
}


def _fmt(value):
    return "—" if value is None else f"{value:.2f}"


def _status_panel(role, state):
    status = state.get("status", "idle")
    st.markdown(f"**Status:** {STATUS_TEXT.get(status, status)}")

    if status == "running":
        progress = state.get("progress") or {}
        total = progress.get("total") or 0
        done = progress.get("done") or 0
        if total:
            st.progress(min(done / total, 1.0), text="Running questions and scoring answers…")
        else:
            st.progress(0.0, text="Starting the pipeline…")
    if status == "failed" and state.get("error"):
        st.error(state["error"])

    if role == "Coordinator":
        st.caption(
            "A run sends every question through the full pipeline and scores it with "
            "an LLM, so it makes many OpenAI calls and can take several minutes."
        )
        if st.button("Run RAGAS evaluation", type="primary", disabled=status == "running"):
            try:
                api.post("/evaluations/ragas/run", {})
                st.rerun()
            except APIError as error:
                st.error(error.message)


def _results(report):
    st.divider()
    cols = st.columns(4)
    aggregate = report.get("aggregate") or {}
    for col, (key, label, help_text) in zip(cols, METRICS):
        item = aggregate.get(key) or {}
        with col, st.container(border=True):
            st.metric(label, _fmt(item.get("mean")), help=help_text)
            st.caption(f"{item.get('n', 0)} of {report.get('total_questions', 0)} questions scored")

    st.caption(
        f"{report.get('scored_questions', 0)} scored · {report.get('not_scored_questions', 0)} not scored · "
        f"judge model {report.get('evaluator_llm')} · RAGAS {report.get('ragas_version')} · "
        f"generated {str(report.get('generated_at', ''))[:19].replace('T', ' ')} UTC"
    )

    if report.get("references_status") != "reviewed":
        st.warning(
            "Reference answers are DRAFTS that nobody has reviewed. Context precision and "
            "recall are only as reliable as those references. Review "
            "data/evaluation/ragas_references.json, then set its status to \"reviewed\"."
        )

    st.markdown("### Per question")
    table = []
    for r in report.get("results", []):
        table.append({
            "ID": r["query_id"],
            "Question": r["question"],
            "Result": "Scored" if r["status"] == "scored" else "Not scored",
            **{label: _fmt((r.get("scores") or {}).get(key)) for key, label, _ in METRICS},
        })
    st.dataframe(table, width="stretch", hide_index=True)

    for r in report.get("results", []):
        with st.expander(f"{r['query_id']} · {r['question']}"):
            if r["status"] == "not_scored":
                st.warning(f"Not scored: {r.get('reason')}")
            st.markdown("**Answer**")
            st.write(r.get("answer") or "No answer returned.")
            if r.get("reference"):
                st.markdown("**Reference answer**")
                st.write(r["reference"])
            st.markdown(f"**Retrieved contexts ({len(r.get('contexts') or [])})**")
            for index, text in enumerate(r.get("contexts") or [], start=1):
                st.caption(f"{index}. {text}")
            for metric, message in (r.get("errors") or {}).items():
                st.caption(f"⚠ {metric}: {message}")


def render_evaluations(role):
    st.markdown("<div class='rw-kicker'>QUALITY & EVALUATION</div>", unsafe_allow_html=True)
    st.title("RAGAS evaluation")
    st.caption(
        "Scores the retrieval-augmented answers on faithfulness, answer relevancy, "
        "context precision and context recall. Scores run from 0 to 1; higher is better."
    )

    try:
        data = api.get("/evaluations/ragas") or {}
    except APIError as error:
        st.error(f"API error ({error.status_code}): {error.message}")
        return

    state = data.get("run") or {}

    # Refresh by itself while a run is in progress.
    if state.get("status") == "running":
        @st.fragment(run_every=5)
        def live():
            fresh = (api.get("/evaluations/ragas") or {}).get("run") or {}
            if fresh.get("status") != "running":
                st.rerun()
            _status_panel(role, fresh)
        live()
    else:
        _status_panel(role, state)

    report = data.get("report")
    if report:
        _results(report)
    else:
        st.info("No evaluation has been run yet. Scores appear here after the first run.")
