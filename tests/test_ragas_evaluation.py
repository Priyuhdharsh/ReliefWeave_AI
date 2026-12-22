"""RAGAS evaluation: cases, scoring, report, background service, API and page.

No OpenAI call is made. The pipeline and the RAGAS metrics are replaced with fakes; the
real RAGAS metric classes are only constructed (offline) to check the wiring.
"""

import json
import math
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest

from src.evaluation import ragas_evaluation as rv
from src.services import ragas_service
from tests.test_attachments import env  # noqa: F401 - API fixture


# ------------------------------------------------------------------ fakes

class FakeMetric:
    def __init__(self, value=0.8, error=None):
        self.value, self.error, self.calls = value, error, []

    async def ascore(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(value=self.value)


def fake_metrics(**overrides):
    base = {name: FakeMetric() for name in rv.METRIC_NAMES}
    base.update(overrides)
    return base


def good_output(**extra):
    return {"answer": "Go to a relief centre.", "contexts": ["Relief centres give food."], "evidence_status": "sufficient", **extra}


def cases(n=2, reference=True):
    return [
        {"query_id": f"Q{i}", "query": f"Question {i}?", "reference": f"Reference {i}." if reference else None}
        for i in range(1, n + 1)
    ]


def run(tmp_path, outputs, metrics=None, case_list=None, **kwargs):
    outputs = iter(outputs)
    return rv.run_evaluation(
        rag_runner=lambda query: next(outputs),
        metrics=metrics or fake_metrics(),
        cases=case_list or cases(),
        references_status="draft",
        report_path=tmp_path / "report.json",
        **kwargs,
    )


# ------------------------------------------------------------------ cases

def test_load_cases_reads_references_and_status(tmp_path):
    truth = tmp_path / "truth.json"
    truth.write_text(json.dumps({"queries": [{"query_id": "Q1", "query": "A?"}, {"query_id": "Q2", "query": "B?"}]}))
    refs = tmp_path / "refs.json"

    assert rv.load_cases(truth, refs) == (
        [{"query_id": "Q1", "query": "A?", "reference": None}, {"query_id": "Q2", "query": "B?", "reference": None}],
        "missing",
    )
    refs.write_text(json.dumps({"status": "draft", "references": {"Q1": " Answer one. "}}))
    loaded, status = rv.load_cases(truth, refs)
    assert status == "draft" and loaded[0]["reference"] == "Answer one." and loaded[1]["reference"] is None
    refs.write_text(json.dumps({"status": "reviewed", "references": {}}))
    assert rv.load_cases(truth, refs)[1] == "reviewed"


def test_shipped_reference_file_covers_every_ground_truth_question():
    loaded, status = rv.load_cases()
    assert len(loaded) == 5 and all(c["reference"] for c in loaded)
    assert status == "draft"  # must stay draft until a person reviews it


# ------------------------------------------------------------------ scoring

def test_scores_are_collected_and_aggregated(tmp_path):
    metrics = fake_metrics(faithfulness=FakeMetric(1.0), answer_relevancy=FakeMetric(0.5))
    report = run(tmp_path, [good_output(), good_output()], metrics)

    assert report["total_questions"] == 2 and report["scored_questions"] == 2
    assert report["aggregate"]["faithfulness"] == {"mean": 1.0, "n": 2}
    assert report["aggregate"]["answer_relevancy"] == {"mean": 0.5, "n": 2}
    assert report["references_status"] == "draft"

    # Each metric receives the inputs RAGAS expects.
    assert metrics["faithfulness"].calls[0] == {
        "user_input": "Question 1?", "response": "Go to a relief centre.", "retrieved_contexts": ["Relief centres give food."]}
    assert "reference" not in metrics["answer_relevancy"].calls[0]
    assert metrics["context_precision"].calls[0]["reference"] == "Reference 1."
    assert metrics["context_recall"].calls[0]["reference"] == "Reference 1."


def test_failed_and_nan_metrics_are_null_never_zero(tmp_path):
    metrics = fake_metrics(
        faithfulness=FakeMetric(error=RuntimeError("model timeout")),
        answer_relevancy=FakeMetric(value=math.nan),
    )
    report = run(tmp_path, [good_output(), good_output()], metrics)
    first = report["results"][0]

    assert first["scores"]["faithfulness"] is None and "RuntimeError" in first["errors"]["faithfulness"]
    assert first["scores"]["answer_relevancy"] is None and "no value" in first["errors"]["answer_relevancy"]
    assert first["scores"]["context_recall"] == 0.8  # the other metrics still ran
    assert report["aggregate"]["faithfulness"] == {"mean": None, "n": 0}


def test_refusals_and_empty_contexts_are_not_scored(tmp_path):
    outputs = [
        good_output(evidence_status="insufficient", answer="I could not find sufficient information."),
        good_output(contexts=[]),
    ]
    metrics = fake_metrics()
    report = run(tmp_path, outputs, metrics)

    assert report["scored_questions"] == 0 and report["not_scored_questions"] == 2
    assert [r["status"] for r in report["results"]] == ["not_scored", "not_scored"]
    assert "insufficient" in report["results"][0]["reason"]
    assert all(not m.calls for m in metrics.values())
    assert report["aggregate"]["faithfulness"]["mean"] is None


def test_reference_metrics_are_skipped_without_a_reference(tmp_path):
    metrics = fake_metrics()
    report = run(tmp_path, [good_output()], metrics, case_list=cases(1, reference=False))
    result = report["results"][0]
    assert result["scores"]["context_precision"] is None and "No reference" in result["errors"]["context_recall"]
    assert result["scores"]["faithfulness"] == 0.8
    assert not metrics["context_precision"].calls


def test_limit_and_progress(tmp_path):
    seen = []
    report = run(tmp_path, [good_output()] * 3, case_list=cases(3), limit=2, progress=lambda d, t: seen.append((d, t)))
    assert report["total_questions"] == 2
    assert seen[-1] == (4, 4)


def test_report_is_saved_and_loadable_and_corruption_is_tolerated(tmp_path):
    run(tmp_path, [good_output(), good_output()])
    path = tmp_path / "report.json"
    assert rv.load_report(path)["total_questions"] == 2
    assert [p.name for p in tmp_path.iterdir()] == ["report.json"]  # no temp files left
    path.write_text("{ not json")
    assert rv.load_report(path) is None
    assert rv.load_report(tmp_path / "missing.json") is None


def test_no_cases_is_a_setup_error(tmp_path):
    with pytest.raises(rv.EvaluationSetupError):
        rv.run_evaluation(rag_runner=lambda q: {}, metrics=fake_metrics(), cases=[], report_path=None)


# ------------------------------------------------------------------ real RAGAS wiring (offline)

def test_make_metrics_builds_the_real_ragas_metrics(monkeypatch):
    import warnings
    warnings.simplefilter("ignore")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real")
    metrics = rv.make_metrics()
    assert list(metrics) == list(rv.METRIC_NAMES)
    assert {m.name for m in metrics.values()} == set(rv.METRIC_NAMES)


def test_make_metrics_fails_clearly_without_a_key_or_with_another_provider(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(rv.EvaluationSetupError, match="OPENAI_API_KEY"):
        rv.make_metrics()

    other = SimpleNamespace(llm=SimpleNamespace(provider="gemini"), embedding=SimpleNamespace(provider="openai"))
    with patch.object(rv, "load_config", return_value=other):
        with pytest.raises(rv.EvaluationSetupError, match="OpenAI"):
            rv.make_metrics()


# ------------------------------------------------------------------ background service

@pytest.fixture()
def service():
    ragas_service.reset_state()
    yield ragas_service
    ragas_service.reset_state()


def wait_until_done(service, timeout=5):
    deadline = time.time() + timeout
    while service.get_state()["status"] == "running" and time.time() < deadline:
        time.sleep(0.02)
    return service.get_state()


def test_service_rejects_a_second_run_and_completes(service):
    release = threading.Event()
    with patch("src.services.ragas_service.run_evaluation", side_effect=lambda **k: release.wait(5)):
        assert service.start_run() is True
        assert service.get_state()["status"] == "running"
        assert service.start_run() is False
        release.set()
        assert wait_until_done(service)["status"] == "completed"


def test_service_failures_show_a_safe_message(service):
    with patch("src.services.ragas_service.run_evaluation", side_effect=RuntimeError("SECRET_PATH /etc")):
        service.start_run()
        state = wait_until_done(service)
    assert state["status"] == "failed" and "SECRET_PATH" not in state["error"]

    with patch("src.services.ragas_service.run_evaluation", side_effect=rv.EvaluationSetupError("OPENAI_API_KEY is not configured.")):
        service.start_run()
        state = wait_until_done(service)
    assert state["error"] == "OPENAI_API_KEY is not configured."


# ------------------------------------------------------------------ API

def test_api_permissions_and_status(env, service):
    client, headers, _, _ = env
    with patch("src.api.evaluation_router.load_report", return_value={"total_questions": 5}):
        ok = client.get("/evaluations/ragas", headers=headers["Coordinator"])
    assert ok.status_code == 200 and ok.json()["report"] == {"total_questions": 5}
    assert ok.json()["run"]["status"] == "idle"

    for role in ("Hospital", "Stakeholder"):
        assert client.get("/evaluations/ragas", headers=headers[role]).status_code == 403
        assert client.post("/evaluations/ragas/run", headers=headers[role], json={}).status_code == 403
    assert client.get("/evaluations/ragas").status_code in (401, 403)


def test_api_run_validation_and_conflict(env, service, monkeypatch):
    client, headers, _, _ = env
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert client.post("/evaluations/ragas/run", headers=headers["Coordinator"], json={}).status_code == 503

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert client.post("/evaluations/ragas/run", headers=headers["Coordinator"], json={"limit": 0}).status_code == 422

    release = threading.Event()
    with patch("src.services.ragas_service.run_evaluation", side_effect=lambda **k: release.wait(5)):
        first = client.post("/evaluations/ragas/run", headers=headers["Coordinator"], json={"limit": 2})
        assert first.status_code == 202 and first.json()["run"]["status"] == "running"
        assert client.post("/evaluations/ragas/run", headers=headers["Coordinator"], json={}).status_code == 409
        release.set()
        wait_until_done(service)
    assert client.get("/evaluations/ragas", headers=headers["Coordinator"]).json()["run"]["status"] == "completed"


# ------------------------------------------------------------------ page

def _report(status="draft"):
    scores = {"faithfulness": 0.9, "answer_relevancy": 0.8, "context_precision": 1.0, "context_recall": None}
    return {
        "generated_at": "2026-12-19T10:00:00+00:00", "ragas_version": "0.4.4", "evaluator_llm": "gpt-4.1-mini",
        "references_status": status, "total_questions": 2, "scored_questions": 1, "not_scored_questions": 1,
        "aggregate": {k: {"mean": v, "n": 0 if v is None else 1} for k, v in scores.items()},
        "results": [
            {"query_id": "Q1", "question": "Where is food?", "reference": "Relief centres.", "answer": "At relief centres.",
             "contexts": ["Relief centres give food."], "status": "scored", "reason": None, "scores": scores,
             "errors": {"context_recall": "The metric returned no value."}},
            {"query_id": "Q2", "question": "Where is water?", "reference": None, "answer": "", "contexts": [],
             "status": "not_scored", "reason": "The pipeline returned no answer.", "scores": {k: None for k in scores}, "errors": {}},
        ],
    }


def _page(role, run_state, report):
    from unittest.mock import patch as _patch
    from streamlit.testing.v1 import AppTest  # noqa: F401
    import streamlit as st
    from frontend.components.evaluations import render_evaluations
    with _patch("frontend.api_client.get", return_value={"run": run_state, "report": report}):
        render_evaluations(role)


@pytest.mark.parametrize("state,status,draft", [("idle", "idle", True), ("idle", "idle", False)])
def test_page_shows_scores_and_draft_warning(state, status, draft):
    from streamlit.testing.v1 import AppTest
    report = _report("draft" if draft else "reviewed")
    at = AppTest.from_function(_page, args=("Coordinator", {"status": status, "progress": {"done": 0, "total": 0}}, report)).run(timeout=30)
    assert not at.exception, [e.value for e in at.exception]
    values = {m.label: m.value for m in at.metric}
    assert values["Faithfulness"] == "0.90" and values["Context recall"] == "—"
    assert [b.label for b in at.button] == ["Run RAGAS evaluation"]
    assert any("DRAFTS" in w.value for w in at.warning) is draft


def test_page_without_a_report_and_for_read_only_role():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_page, args=("Coordinator", {"status": "idle", "progress": {}}, None)).run(timeout=30)
    assert not at.exception and any("No evaluation has been run" in i.value for i in at.info)

    failed = AppTest.from_function(_page, args=("Coordinator", {"status": "failed", "error": "OPENAI_API_KEY is not configured.", "progress": {}}, None)).run(timeout=30)
    assert any("OPENAI_API_KEY" in e.value for e in failed.error)


# ------------------------------------------------------------------ real RAGAS metrics against a mock OpenAI

import json as _json

def synth(schema, defs):
    """Build a minimal valid instance from a JSON schema."""
    if "$ref" in schema:
        return synth(defs[schema["$ref"].split("/")[-1]], defs)
    if "anyOf" in schema:
        options = [o for o in schema["anyOf"] if o.get("type") != "null"]
        return synth(options[0], defs) if options else None
    if "enum" in schema:
        return schema["enum"][0]
    t = schema.get("type")
    if t == "object":
        return {k: synth(v, defs) for k, v in schema.get("properties", {}).items()}
    if t == "array":
        return [synth(schema.get("items", {}), defs)]
    if t == "integer": return 1
    if t == "number": return 1.0
    if t == "boolean": return True
    return "Relief centres give food to displaced families."

def handler(request: httpx.Request):
    body = _json.loads(request.content or b"{}")
    path = request.url.path
    if path.endswith("/embeddings"):
        inputs = body["input"] if isinstance(body["input"], list) else [body["input"]]
        data = [{"object": "embedding", "index": i, "embedding": [0.1 * (i + 1), 0.2, 0.3, 0.4]} for i, _ in enumerate(inputs)]
        return httpx.Response(200, json={"object": "list", "data": data, "model": "x", "usage": {"prompt_tokens": 1, "total_tokens": 1}})
    schema = None
    if "response_format" in body and body["response_format"].get("json_schema"):
        schema = body["response_format"]["json_schema"]["schema"]
    elif body.get("tools"):
        schema = body["tools"][0]["function"]["parameters"]
    if schema is None:
        text = body["messages"][0]["content"]
        start = text.index("{", text.index("json_schema"))
        schema, _ = _json.JSONDecoder().raw_decode(text[start:])
    defs = (schema or {}).get("$defs", {})
    payload = synth(schema, defs) if schema else {}
    msg = {"role": "assistant", "content": _json.dumps(payload)}
    if body.get("tools"):
        msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": body["tools"][0]["function"]["name"], "arguments": _json.dumps(payload)}}]}
    return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}], "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 1}})



def handler(request: httpx.Request):
    body = _json.loads(request.content or b"{}")
    path = request.url.path
    if path.endswith("/embeddings"):
        inputs = body["input"] if isinstance(body["input"], list) else [body["input"]]
        data = [{"object": "embedding", "index": i, "embedding": [0.1 * (i + 1), 0.2, 0.3, 0.4]} for i, _ in enumerate(inputs)]
        return httpx.Response(200, json={"object": "list", "data": data, "model": "x", "usage": {"prompt_tokens": 1, "total_tokens": 1}})
    schema = None
    if "response_format" in body and body["response_format"].get("json_schema"):
        schema = body["response_format"]["json_schema"]["schema"]
    elif body.get("tools"):
        schema = body["tools"][0]["function"]["parameters"]
    if schema is None:
        text = body["messages"][0]["content"]
        start = text.index("{", text.index("json_schema"))
        schema, _ = _json.JSONDecoder().raw_decode(text[start:])
    defs = (schema or {}).get("$defs", {})
    payload = synth(schema, defs) if schema else {}
    msg = {"role": "assistant", "content": _json.dumps(payload)}
    if body.get("tools"):
        msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": body["tools"][0]["function"]["name"], "arguments": _json.dumps(payload)}}]}
    return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}], "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 1}})



def test_real_ragas_metrics_accept_our_arguments_through_a_mock_openai():
    """Drives the real RAGAS 0.4 metric classes via _score_case.

    The mock invents the model replies, so the numbers mean nothing; this only proves
    that the arguments and result handling match the installed RAGAS version.
    """
    import asyncio
    import warnings
    import httpx
    from openai import AsyncOpenAI

    warnings.simplefilter("ignore")
    from ragas.embeddings.base import embedding_factory
    from ragas.llms import llm_factory
    from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, ContextRecall, Faithfulness

    async def go():
        client = AsyncOpenAI(api_key="sk-test", http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        llm = llm_factory("gpt-4.1-mini", client=client)
        embeddings = embedding_factory("openai", model="text-embedding-3-small", client=client)
        metrics = {
            "faithfulness": Faithfulness(llm=llm),
            "answer_relevancy": AnswerRelevancy(llm=llm, embeddings=embeddings),
            "context_precision": ContextPrecision(llm=llm),
            "context_recall": ContextRecall(llm=llm),
        }
        case = {"query_id": "Q1", "query": "Where can families get food?", "reference": "Families can approach designated relief centres."}
        output = {"answer": "Families can go to relief centres.", "contexts": ["Families can approach designated relief centres to request food."]}
        return await rv._score_case(case, output, metrics, asyncio.Semaphore(2))

    result = asyncio.run(go())
    assert result["errors"] == {}
    assert all(isinstance(v, float) for v in result["scores"].values())
