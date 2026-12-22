"""RAGAS evaluation of the Agentic RAG pipeline.

For each question in ground_truth.json the real pipeline is run in its normal mode,
and the answer plus the contexts it actually used are scored with four RAGAS metrics:

- faithfulness:       is every claim in the answer supported by the retrieved context?
- answer_relevancy:   does the answer address the question?
- context_precision:  are the useful contexts ranked first? (needs a reference answer)
- context_recall:     does the context cover what the reference answer says? (needs a reference)

Scoring calls an LLM and an embedding model, so a run makes many OpenAI requests.

Run from the project root:

    python -m src.evaluation.ragas_evaluation [--limit N] [--concurrency N]

Notes on honesty of the numbers:
- Questions where the pipeline declined to answer (insufficient evidence, nothing
  retrieved) are reported as "not scored", not as zero.
- A metric that fails or returns NaN is stored as null with the error, never as 0.
- Reference answers live in data/evaluation/ragas_references.json and are drafts until
  a person has reviewed them.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

from src.core.config import load_config

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Load .env when this module is run on its own (python -m src.evaluation.ragas_evaluation).
# Variables already set in the environment are not overridden.
load_dotenv(PROJECT_ROOT / ".env")
GROUND_TRUTH_PATH = PROJECT_ROOT / "ground_truth.json"
REFERENCES_PATH = PROJECT_ROOT / "data" / "evaluation" / "ragas_references.json"
REPORT_PATH = PROJECT_ROOT / "reports" / "ragas_report.json"

class EvaluationSetupError(ValueError):
    """The evaluation cannot start because of a configuration problem.

    The message is written for users and is safe to show them.
    """


METRIC_NAMES = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
NEEDS_REFERENCE = {"context_precision", "context_recall"}
DEFAULT_CONCURRENCY = 4
MAX_ANSWER_CHARS = 4000
MAX_CONTEXT_CHARS = 2000


# ----------------------------------------------------------------------------
# Cases
# ----------------------------------------------------------------------------

def load_cases(
    ground_truth_path: Path = GROUND_TRUTH_PATH,
    references_path: Path = REFERENCES_PATH,
) -> tuple[list[dict], str]:
    """Return ``(cases, references_status)``.

    references_status is "reviewed", "draft" or "missing". Cases without a reference
    answer get ``reference=None`` and skip the two reference-based metrics.
    """
    ground_truth = json.loads(Path(ground_truth_path).read_text(encoding="utf-8"))
    queries = ground_truth.get("queries") or []

    references, status = {}, "missing"
    path = Path(references_path)
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        references = data.get("references") or {}
        status = "reviewed" if data.get("status") == "reviewed" else "draft"

    return [
        {
            "query_id": item["query_id"],
            "query": item["query"],
            "reference": (references.get(item["query_id"]) or "").strip() or None,
        }
        for item in queries
    ], status


# ----------------------------------------------------------------------------
# Running the pipeline
# ----------------------------------------------------------------------------

def initial_state(query: str) -> dict:
    return {
        "query": query,
        "ground_truth_query_id": None,
        "ground_truth_metrics": {},
        "benchmark_mode": False,
        "benchmark_top_k": 3,
        "reranked_documents": [],
        "requires_retrieval": False,
        "query_type": "",
        "sub_queries": [],
        "essential_sub_queries": [],
        "supplementary_sub_queries": [],
        "documents": [],
        "coverage_report": {},
        "relevance": "",
        "relevance_evaluation": None,
        "support_evaluation": None,
        "usefulness_evaluation": None,
        "confidence_evaluation": None,
        "answer": "",
        "citation_context": "",
        "references": {},
        "retry_count": 0,
        "route": "",
        "previous_supported_sub_queries": [],
        "new_document_count": 0,
        "evidence_status": "pending",
        "fallback_reason": "",
    }


def build_rag_runner() -> Callable[[str], dict]:
    """Create a function that runs one question through the real Agentic RAG graph."""
    from src.workflows.agentic_rag import build_agentic_graph, initialize_resources

    app = build_agentic_graph(initialize_resources())

    def run(query: str) -> dict:
        result = app.invoke(initial_state(query))
        documents = result.get("documents") or []
        return {
            "answer": (result.get("answer") or "").strip(),
            "contexts": [
                d.page_content for d in documents if str(getattr(d, "page_content", "")).strip()
            ],
            "evidence_status": result.get("evidence_status", "unknown"),
            "retry_count": result.get("retry_count", 0),
        }

    return run


def unscored_reason(output: dict) -> str | None:
    """Why this output cannot be scored by RAGAS, or None when it can."""
    if not output.get("answer"):
        return "The pipeline returned no answer."
    if output.get("evidence_status") == "insufficient":
        return "The pipeline declined to answer because the evidence was insufficient."
    if not output.get("contexts"):
        return "No context was retrieved, so there is nothing to score against."
    return None


# ----------------------------------------------------------------------------
# Scoring
# ----------------------------------------------------------------------------

def make_metrics() -> dict:
    """Build the four RAGAS metrics using the project's OpenAI configuration."""
    config = load_config()
    if config.llm.provider != "openai" or config.embedding.provider != "openai":
        raise EvaluationSetupError("RAGAS evaluation currently supports the OpenAI provider only.")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise EvaluationSetupError("OPENAI_API_KEY is not configured.")

    from openai import AsyncOpenAI
    from ragas.embeddings.base import embedding_factory
    from ragas.llms import llm_factory
    from ragas.metrics.collections import (
        AnswerRelevancy,
        ContextPrecision,
        ContextRecall,
        Faithfulness,
    )

    client = AsyncOpenAI(api_key=api_key)
    llm = llm_factory(config.llm.openai.model, client=client)
    embeddings = embedding_factory(
        "openai", model=config.embedding.openai.model, client=client
    )
    return {
        "faithfulness": Faithfulness(llm=llm),
        "answer_relevancy": AnswerRelevancy(llm=llm, embeddings=embeddings),
        "context_precision": ContextPrecision(llm=llm),
        "context_recall": ContextRecall(llm=llm),
    }


def _clean(value) -> float | None:
    """Convert a RAGAS result value to a JSON-safe float, or None."""
    value = getattr(value, "value", value)
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) or math.isinf(number) else round(number, 4)


async def _score_metric(name: str, metric, case: dict, output: dict):
    question, answer, contexts = case["query"], output["answer"], output["contexts"]
    if name == "faithfulness":
        return await metric.ascore(user_input=question, response=answer, retrieved_contexts=contexts)
    if name == "answer_relevancy":
        return await metric.ascore(user_input=question, response=answer)
    if name == "context_precision":
        return await metric.ascore(user_input=question, reference=case["reference"], retrieved_contexts=contexts)
    return await metric.ascore(user_input=question, retrieved_contexts=contexts, reference=case["reference"])


async def _score_case(case: dict, output: dict, metrics: dict, semaphore: asyncio.Semaphore) -> dict:
    scores = {name: None for name in METRIC_NAMES}
    errors: dict[str, str] = {}

    for name in METRIC_NAMES:
        if name in NEEDS_REFERENCE and not case.get("reference"):
            errors[name] = "No reference answer for this question."
            continue
        try:
            async with semaphore:
                scores[name] = _clean(await _score_metric(name, metrics[name], case, output))
            if scores[name] is None:
                errors[name] = "The metric returned no value."
        except Exception as exc:  # one failing metric must not lose the others
            logger.warning("RAGAS metric %s failed for %s: %s", name, case["query_id"], type(exc).__name__)
            errors[name] = f"{type(exc).__name__}: {str(exc)[:200]}"
    return {"scores": scores, "errors": errors}


async def _score_all(items: list[tuple[dict, dict]], metrics: dict, concurrency: int) -> list[dict]:
    semaphore = asyncio.Semaphore(max(1, concurrency))
    return await asyncio.gather(*(_score_case(c, o, metrics, semaphore) for c, o in items))


def aggregate(results: list[dict]) -> dict:
    """Mean score per metric over the questions where that metric produced a value."""
    summary = {}
    for name in METRIC_NAMES:
        values = [r["scores"][name] for r in results if r.get("scores", {}).get(name) is not None]
        summary[name] = {
            "mean": round(sum(values) / len(values), 4) if values else None,
            "n": len(values),
        }
    return summary


# ----------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------

def save_report(report: dict, path: Path = REPORT_PATH) -> None:
    """Write the report atomically so a reader never sees a half-written file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False)
        os.replace(temp_name, path)
    except Exception:
        Path(temp_name).unlink(missing_ok=True)
        raise


def load_report(path: Path = REPORT_PATH) -> dict | None:
    path = Path(path)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("The RAGAS report could not be read.")
        return None


def run_evaluation(
    limit: int | None = None,
    concurrency: int = DEFAULT_CONCURRENCY,
    *,
    rag_runner: Callable[[str], dict] | None = None,
    metrics: dict | None = None,
    cases: list[dict] | None = None,
    references_status: str | None = None,
    report_path: Path | None = REPORT_PATH,
    progress: Callable[[int, int], None] | None = None,
) -> dict:
    """Run the pipeline and RAGAS over the evaluation questions and save a report.

    The keyword arguments let tests (and other callers) supply their own pipeline
    runner, metrics and cases.
    """
    if cases is None:
        cases, references_status = load_cases()
    cases = cases[:limit] if limit else cases
    if not cases:
        raise EvaluationSetupError("There are no evaluation questions.")

    started = datetime.now(timezone.utc)
    # Check the OpenAI setup first so a missing key fails fast, before the pipeline loads.
    metrics = metrics or make_metrics()
    rag_runner = rag_runner or build_rag_runner()

    outputs = []
    for index, case in enumerate(cases, start=1):
        outputs.append(rag_runner(case["query"]))
        if progress:
            progress(index, len(cases) * 2)

    scorable = [(c, o) for c, o in zip(cases, outputs) if unscored_reason(o) is None]
    scored = asyncio.run(_score_all(scorable, metrics, concurrency)) if scorable else []
    scored_iter = iter(scored)
    if progress:
        progress(len(cases) * 2, len(cases) * 2)

    results = []
    for case, output in zip(cases, outputs):
        reason = unscored_reason(output)
        entry = {
            "query_id": case["query_id"],
            "question": case["query"],
            "reference": case["reference"],
            "answer": output["answer"][:MAX_ANSWER_CHARS],
            "contexts": [text[:MAX_CONTEXT_CHARS] for text in output["contexts"]],
            "evidence_status": output.get("evidence_status", "unknown"),
            "status": "not_scored" if reason else "scored",
            "reason": reason,
            "scores": {name: None for name in METRIC_NAMES},
            "errors": {},
        }
        if not reason:
            entry.update(next(scored_iter))
        results.append(entry)

    config = load_config()
    report = {
        "generated_at": started.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "ragas_version": _ragas_version(),
        "evaluator_llm": config.llm.openai.model,
        "evaluator_embeddings": config.embedding.openai.model,
        "references_status": references_status or "missing",
        "total_questions": len(results),
        "scored_questions": sum(r["status"] == "scored" for r in results),
        "not_scored_questions": sum(r["status"] == "not_scored" for r in results),
        "aggregate": aggregate(results),
        "results": results,
    }
    if report_path:
        save_report(report, report_path)
    return report


def _ragas_version() -> str:
    try:
        import ragas
        return ragas.__version__
    except Exception:
        return "unknown"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the RAGAS evaluation.")
    parser.add_argument("--limit", type=int, default=None, help="Only evaluate the first N questions.")
    parser.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY)
    args = parser.parse_args()

    report = run_evaluation(limit=args.limit, concurrency=args.concurrency)

    print("\nRAGAS evaluation complete")
    print(f"References: {report['references_status']}")
    print(f"Scored {report['scored_questions']} of {report['total_questions']} questions")
    for name, item in report["aggregate"].items():
        mean = "n/a" if item["mean"] is None else f"{item['mean']:.3f}"
        print(f"  {name:<18} {mean}  (n={item['n']})")
    print(f"Report saved to {REPORT_PATH}")


if __name__ == "__main__":
    main()
