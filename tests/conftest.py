import os

# Do not load the RAG models when tests start the app.
os.environ.setdefault("RELIEFWEAVE_WARMUP", "0")


# ---------------------------------------------------------------------------
# Offline fakes for tests that would otherwise call the OpenAI API.
# Opt in with `pytestmark = pytest.mark.usefixtures("offline_ai")`.
# ---------------------------------------------------------------------------
import pytest
from langchain_core.embeddings import FakeEmbeddings


class _FakeResponse:
    def __init__(self, content):
        self.content = content


class _FakeStructuredLLM:
    """Stands in for llm.with_structured_output(CRAGEvaluation)."""

    def __init__(self, schema):
        self.schema = schema

    def invoke(self, prompt, *args, **kwargs):
        # Every sub-query is reported as supported by document 0.
        return self.schema(
            decision="correct",
            reason="Offline fake: evidence supports sub-queries 0 and 1.",
            supported_sub_queries=[0, 1],
            missing_sub_queries=[],
            evidence=[
                {"document_id": 0, "supported_sub_queries": [0, 1]},
            ],
        )


class FakeLLM:
    def invoke(self, prompt, *args, **kwargs):
        # Query rewriter: return a fixed, search-friendly query.
        return _FakeResponse("food assistance relief centres distribution")

    def with_structured_output(self, schema, *args, **kwargs):
        return _FakeStructuredLLM(schema)


@pytest.fixture
def offline_ai(monkeypatch):
    """Replace the OpenAI LLM and embeddings with local fakes."""
    monkeypatch.setattr(
        "src.retrieval.vector_store.get_embedding_model",
        lambda: FakeEmbeddings(size=64),
    )
    for target in (
        "src.retrieval.crag_evaluator.get_llm",
        "src.retrieval.query_rewriter.get_llm",
    ):
        monkeypatch.setattr(target, lambda: FakeLLM())
    # The cross-encoder reranker is a local, cached model. Stop it from
    # contacting the Hugging Face Hub so it loads from the cache only.
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setattr("huggingface_hub.constants.HF_HUB_OFFLINE", True, raising=False)
