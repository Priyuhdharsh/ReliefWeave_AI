import json
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

import src.agents.react_agent as react_agent


# ============================================================
# Fixtures and helpers
# ============================================================

@pytest.fixture
def resources():
    return {
        "vector_store": object(),
        "bm25": object(),
        "chunks": [],
        "reranker": object(),
    }


@pytest.fixture
def mock_agent_setup(monkeypatch, resources):
    """Prevent tests from loading real documents, models, or embeddings."""
    monkeypatch.setattr(
        react_agent, "initialize_resources", lambda: resources
    )

    class FakeBoundLLM:
        def invoke(self, messages):
            raise AssertionError("LLM invocation should be mocked per test.")

    class FakeLLM:
        def bind_tools(self, tools):
            assert len(tools) == 1
            return FakeBoundLLM()

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())
    monkeypatch.setattr(
        react_agent,
        "create_hybrid_search_tool",
        lambda resources: object(),
    )
    return resources


def make_document(
    source="guide.pdf",
    chunk_id="chunk-1",
    content="Food assistance is available.",
):
    return {
        "source": source,
        "chunk_id": chunk_id,
        "content": content,
    }


def make_action(
    query="food assistance",
    call_id="call-test-1",
):
    return {
        "decision": "action",
        "tool": "hybrid_search",
        "tool_input": query,
        "tool_call_id": call_id,
        "assistant_message": AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "hybrid_search",
                    "args": {"query": query},
                    "id": call_id,
                    "type": "tool_call",
                }
            ],
        ),
    }


def make_final(answer="Food assistance is available at relief centers."):
    return {
        "decision": "final",
        "answer": answer,
        "assistant_message": AIMessage(content=answer),
    }


def completed_validation():
    return {
        "status": "completed",
        "missing_requirements": [],
        "reason": "All requirements are supported.",
    }


# ============================================================
# 1. Helper tests
# ============================================================

def test_normalize_action_ignores_case_and_extra_whitespace():
    first = {
        "tool": " HYBRID_SEARCH ",
        "tool_input": " Food   Assistance Centers ",
    }
    second = {
        "tool": "hybrid_search",
        "tool_input": "food assistance centers",
    }

    assert react_agent.normalize_action(first) == (
        react_agent.normalize_action(second)
    )


def test_normalize_action_handles_missing_fields():
    assert react_agent.normalize_action({}) == ("", "")


def test_get_evidence_key_prefers_source_and_chunk_id():
    first = make_document(
        source=" Guide.PDF ",
        chunk_id=" Chunk-1 ",
        content="First text",
    )
    second = make_document(
        source="guide.pdf",
        chunk_id="chunk-1",
        content="Different text",
    )

    assert react_agent.get_evidence_key(first) == (
        react_agent.get_evidence_key(second)
    )


def test_get_evidence_key_falls_back_to_normalized_content():
    first = make_document(
        chunk_id="Unknown",
        content="  Food   assistance is available. ",
    )
    second = make_document(
        chunk_id="",
        content="food assistance is available.",
    )

    assert react_agent.get_evidence_key(first) == (
        react_agent.get_evidence_key(second)
    )


# ============================================================
# 2. Native tool creation tests
# ============================================================

def test_create_hybrid_search_tool_returns_langchain_tool(
    monkeypatch, resources
):
    document = SimpleNamespace(
        metadata={"source": "food.txt", "chunk_id": "food-1"},
        page_content="Emergency food is distributed at relief centers.",
    )

    hybrid_calls = []
    rerank_calls = []

    def fake_hybrid_search(**kwargs):
        hybrid_calls.append(kwargs)
        return [{"document": document}]

    def fake_rerank_documents(**kwargs):
        rerank_calls.append(kwargs)
        return [{"document": document}]

    monkeypatch.setattr(
        react_agent, "hybrid_search", fake_hybrid_search
    )
    monkeypatch.setattr(
        react_agent, "rerank_documents", fake_rerank_documents
    )

    search_tool = react_agent.create_hybrid_search_tool(
        resources,
        top_k=2,
    )

    result = search_tool.invoke({"query": "food assistance"})
    parsed = json.loads(result)

    assert search_tool.name == "hybrid_search"
    assert len(parsed) == 1
    assert parsed[0]["source"] == "food.txt"
    assert parsed[0]["chunk_id"] == "food-1"
    assert hybrid_calls[0]["query"] == "food assistance"
    assert rerank_calls[0]["top_k"] == 2


def test_create_hybrid_search_tool_returns_empty_json_when_no_results(
    monkeypatch, resources
):
    monkeypatch.setattr(
        react_agent, "hybrid_search", lambda **kwargs: []
    )

    search_tool = react_agent.create_hybrid_search_tool(resources)

    assert json.loads(
        search_tool.invoke({"query": "unknown topic"})
    ) == []


def test_create_hybrid_search_tool_rejects_empty_query(resources):
    search_tool = react_agent.create_hybrid_search_tool(resources)

    with pytest.raises(ValueError, match="Search query cannot be empty"):
        search_tool.invoke({"query": "   "})


def test_create_hybrid_search_tool_propagates_retrieval_error(
    monkeypatch, resources
):
    def fail_search(**kwargs):
        raise RuntimeError("retrieval unavailable")

    monkeypatch.setattr(react_agent, "hybrid_search", fail_search)
    search_tool = react_agent.create_hybrid_search_tool(resources)

    with pytest.raises(RuntimeError, match="retrieval unavailable"):
        search_tool.invoke({"query": "food assistance"})


# ============================================================
# 3. Native LLM decision parsing tests
# ============================================================

def test_get_react_decision_parses_native_tool_call():
    response = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "hybrid_search",
                "args": {"query": "food assistance"},
                "id": "call-123",
                "type": "tool_call",
            }
        ],
    )

    class FakeLLM:
        def invoke(self, messages):
            return response

    decision = react_agent.get_react_decision(
        messages=[HumanMessage(content="Find food assistance")],
        llm_with_tools=FakeLLM(),
    )

    assert decision["decision"] == "action"
    assert decision["tool"] == "hybrid_search"
    assert decision["tool_input"] == "food assistance"
    assert decision["tool_call_id"] == "call-123"
    assert decision["assistant_message"] is response


def test_get_react_decision_parses_final_answer():
    response = AIMessage(content="Food assistance is available.")

    class FakeLLM:
        def invoke(self, messages):
            return response

    decision = react_agent.get_react_decision([], FakeLLM())

    assert decision["decision"] == "final"
    assert decision["answer"] == "Food assistance is available."
    assert decision["assistant_message"] is response


def test_get_react_decision_rejects_multiple_tool_calls():
    response = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "hybrid_search",
                "args": {"query": "food"},
                "id": "call-1",
                "type": "tool_call",
            },
            {
                "name": "hybrid_search",
                "args": {"query": "water"},
                "id": "call-2",
                "type": "tool_call",
            },
        ],
    )

    class FakeLLM:
        def invoke(self, messages):
            return response

    with pytest.raises(ValueError, match="Expected one tool call"):
        react_agent.get_react_decision([], FakeLLM())


def test_get_react_decision_rejects_unsupported_tool():
    response = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "delete_records",
                "args": {"query": "all"},
                "id": "call-1",
                "type": "tool_call",
            }
        ],
    )

    class FakeLLM:
        def invoke(self, messages):
            return response

    with pytest.raises(ValueError, match="Unsupported tool selected"):
        react_agent.get_react_decision([], FakeLLM())


@pytest.mark.parametrize("query", ["", " ", None, 123])
def test_get_react_decision_rejects_invalid_tool_query(query):
    response = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "hybrid_search",
                "args": {"query": query},
                "id": "call-1",
                "type": "tool_call",
            }
        ],
    )

    class FakeLLM:
        def invoke(self, messages):
            return response

    with pytest.raises(ValueError, match="Tool query cannot be empty"):
        react_agent.get_react_decision([], FakeLLM())


@pytest.mark.parametrize("content", ["", "   "])
def test_get_react_decision_rejects_empty_final_answer(content):
    response = AIMessage(content=content)

    class FakeLLM:
        def invoke(self, messages):
            return response

    with pytest.raises(ValueError, match="neither a tool call nor a final answer"):
        react_agent.get_react_decision([], FakeLLM())


def test_get_react_decision_handles_text_blocks_in_final_answer():
    response = SimpleNamespace(
        tool_calls=[],
        content=[
            {"type": "text", "text": "Food assistance "},
            {"type": "text", "text": "is available."},
        ],
    )

    class FakeLLM:
        def invoke(self, messages):
            return response

    decision = react_agent.get_react_decision([], FakeLLM())

    assert decision["answer"] == "Food assistance  is available."


def test_get_react_decision_propagates_llm_error():
    class FakeLLM:
        def invoke(self, messages):
            raise RuntimeError("model unavailable")

    with pytest.raises(RuntimeError, match="model unavailable"):
        react_agent.get_react_decision([], FakeLLM())


# ============================================================
# 4. Native tool execution tests
# ============================================================

class FakeHybridTool:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def invoke(self, payload):
        self.calls.append(payload)
        return self.result


def test_execute_react_action_invokes_registered_tool():
    expected = [make_document()]
    tool = FakeHybridTool(json.dumps(expected))

    result = react_agent.execute_react_action(
        make_action(),
        tool,
    )

    assert result == expected
    assert tool.calls == [{"query": "food assistance"}]


def test_execute_react_action_rejects_non_action_decision():
    with pytest.raises(ValueError, match="Invalid action decision"):
        react_agent.execute_react_action(
            {"decision": "final", "answer": "Done"},
            FakeHybridTool("[]"),
        )


def test_execute_react_action_rejects_unsupported_tool():
    decision = make_action()
    decision["tool"] = "unknown"

    with pytest.raises(ValueError, match="Unsupported tool"):
        react_agent.execute_react_action(
            decision,
            FakeHybridTool("[]"),
        )


@pytest.mark.parametrize("tool_input", ["", " ", None, 123])
def test_execute_react_action_rejects_invalid_tool_input(tool_input):
    decision = make_action()
    decision["tool_input"] = tool_input

    with pytest.raises(ValueError, match="Tool input cannot be empty"):
        react_agent.execute_react_action(
            decision,
            FakeHybridTool("[]"),
        )


def test_execute_react_action_rejects_invalid_json():
    with pytest.raises(ValueError, match="invalid JSON"):
        react_agent.execute_react_action(
            make_action(),
            FakeHybridTool("not-json"),
        )


@pytest.mark.parametrize("payload", ['{"not": "a list"}', '"text"', "123"])
def test_execute_react_action_rejects_non_list_json(payload):
    with pytest.raises(ValueError, match="must return a list"):
        react_agent.execute_react_action(
            make_action(),
            FakeHybridTool(payload),
        )


def test_execute_react_action_returns_empty_list():
    assert react_agent.execute_react_action(
        make_action(),
        FakeHybridTool("[]"),
    ) == []


# ============================================================
# 5. Goal completion validator tests
# ============================================================

@pytest.mark.parametrize(
    "status",
    ["completed", "partially_completed", "not_completed"],
)
def test_validate_goal_completion_accepts_supported_statuses(
    monkeypatch, status
):
    payload = {
        "status": status,
        "missing_requirements": [],
        "reason": "Evaluation reason.",
    }

    class FakeLLM:
        def invoke(self, messages):
            return SimpleNamespace(content=json.dumps(payload))

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())

    result = react_agent.validate_goal_completion(
        "Find food assistance",
        [make_document()],
        "Food assistance is available.",
    )

    assert result["status"] == status


def test_validate_goal_completion_normalizes_status_case_and_whitespace(
    monkeypatch,
):
    payload = {
        "status": " COMPLETED ",
        "missing_requirements": [],
        "reason": "All requirements met.",
    }

    class FakeLLM:
        def invoke(self, messages):
            return SimpleNamespace(content=json.dumps(payload))

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())

    result = react_agent.validate_goal_completion(
        "Find food assistance", [], "Food assistance is available."
    )

    assert result["status"] == "completed"


def test_validate_goal_completion_rejects_invalid_json(monkeypatch):
    class FakeLLM:
        def invoke(self, messages):
            return SimpleNamespace(content="not-json")

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())

    with pytest.raises(ValueError, match="Invalid validation response"):
        react_agent.validate_goal_completion("goal", [], "answer")


@pytest.mark.parametrize("content", ['["completed"]', '"completed"', "123", "null"])
def test_validate_goal_completion_requires_json_object(
    monkeypatch, content
):
    class FakeLLM:
        def invoke(self, messages):
            return SimpleNamespace(content=content)

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())

    with pytest.raises(ValueError, match="JSON object"):
        react_agent.validate_goal_completion("goal", [], "answer")


def test_validate_goal_completion_rejects_unknown_status(monkeypatch):
    payload = {
        "status": "valid",
        "missing_requirements": [],
        "reason": "Looks good.",
    }

    class FakeLLM:
        def invoke(self, messages):
            return SimpleNamespace(content=json.dumps(payload))

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())

    with pytest.raises(ValueError, match="Invalid goal-completion status"):
        react_agent.validate_goal_completion("goal", [], "answer")


@pytest.mark.parametrize(
    "missing_requirements",
    [None, "address", 123, {"item": "address"}],
)
def test_validate_goal_completion_requires_missing_requirements_list(
    monkeypatch, missing_requirements
):
    payload = {
        "status": "partially_completed",
        "missing_requirements": missing_requirements,
        "reason": "Some details are missing.",
    }

    class FakeLLM:
        def invoke(self, messages):
            return SimpleNamespace(content=json.dumps(payload))

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())

    with pytest.raises(ValueError, match="must be a list"):
        react_agent.validate_goal_completion("goal", [], "answer")


@pytest.mark.parametrize("items", [[""], [1], [None], ["ok", " "]])
def test_validate_goal_completion_rejects_invalid_missing_requirement_items(
    monkeypatch, items
):
    payload = {
        "status": "partially_completed",
        "missing_requirements": items,
        "reason": "Some details are missing.",
    }

    class FakeLLM:
        def invoke(self, messages):
            return SimpleNamespace(content=json.dumps(payload))

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())

    with pytest.raises(ValueError, match="non-empty string"):
        react_agent.validate_goal_completion("goal", [], "answer")


@pytest.mark.parametrize("reason", ["", " ", None, 123])
def test_validate_goal_completion_rejects_invalid_reason(
    monkeypatch, reason
):
    payload = {
        "status": "completed",
        "missing_requirements": [],
        "reason": reason,
    }

    class FakeLLM:
        def invoke(self, messages):
            return SimpleNamespace(content=json.dumps(payload))

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())

    with pytest.raises(ValueError, match="reason cannot be empty"):
        react_agent.validate_goal_completion("goal", [], "answer")


def test_validate_goal_completion_propagates_llm_error(monkeypatch):
    class FakeLLM:
        def invoke(self, messages):
            raise RuntimeError("validation model unavailable")

    monkeypatch.setattr(react_agent, "get_llm", lambda: FakeLLM())

    with pytest.raises(RuntimeError, match="validation model unavailable"):
        react_agent.validate_goal_completion("goal", [], "answer")


# ============================================================
# 6. ReAct loop and state-management tests
# ============================================================

def test_run_react_agent_completes_after_validated_final_answer(
    monkeypatch, mock_agent_setup
):
    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: make_final(),
    )
    monkeypatch.setattr(
        react_agent,
        "validate_goal_completion",
        lambda **kwargs: completed_validation(),
    )

    result = react_agent.run_react_agent("Find food assistance")

    assert result["status"] == "completed"
    assert result["iterations"] == 1
    assert result["result"] == (
        "Food assistance is available at relief centers."
    )
    assert result["missing_requirements"] == []


def test_run_react_agent_executes_tool_and_sends_matching_tool_message(
    monkeypatch, mock_agent_setup
):
    captured = {}

    def fake_decision(messages, llm_with_tools):
        captured["messages_before_final"] = list(messages)
        return make_final()

    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        fake_decision,
    )

    def fake_execute_react_action(decision, hybrid_tool):
        captured["decision"] = decision
        return [make_document()]

    monkeypatch.setattr(
        react_agent,
        "execute_react_action",
        fake_execute_react_action,
    )
    monkeypatch.setattr(
        react_agent,
        "validate_goal_completion",
        lambda **kwargs: completed_validation(),
    )

    decisions = iter([make_action(), make_final()])
    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: next(decisions),
    )

    result = react_agent.run_react_agent("Find food assistance")

    assert result["status"] == "completed"
    assert result["iterations"] == 2
    assert result["history"][0]["new_evidence_count"] == 1


def test_run_react_agent_stops_at_duplicate_action_limit(
    monkeypatch, mock_agent_setup
):
    decisions = iter([
        make_action("food assistance", "call-1"),
        make_action("food assistance", "call-2"),
        make_action("food assistance", "call-3"),
    ])
    execution_calls = []

    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: next(decisions),
    )

    def fake_execute_react_action(decision, hybrid_tool):
        execution_calls.append(decision)
        return [make_document()]

    monkeypatch.setattr(
        react_agent,
        "execute_react_action",
        fake_execute_react_action,
    )

    result = react_agent.run_react_agent(
        "Find food assistance",
        max_iterations=5,
        max_duplicate_actions=2,
        max_no_new_evidence=3,
    )

    assert result["status"] == "duplicate_action_limit_reached"
    assert result["iterations"] == 3
    assert len(execution_calls) == 1
    assert result["history"][-1]["duplicate_action"] is True


def test_run_react_agent_stops_after_repeated_no_new_evidence(
    monkeypatch, mock_agent_setup
):
    decisions = iter([
        make_action("query one", "call-1"),
        make_action("query two", "call-2"),
        make_action("query three", "call-3"),
    ])

    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: next(decisions),
    )
    monkeypatch.setattr(
        react_agent,
        "execute_react_action",
        lambda **kwargs: [make_document()],
    )

    result = react_agent.run_react_agent(
        "Find food assistance",
        max_iterations=5,
        max_duplicate_actions=3,
        max_no_new_evidence=2,
    )

    assert result["status"] == "no_new_evidence_limit_reached"
    assert result["iterations"] == 3
    assert [
        item["new_evidence_count"] for item in result["history"]
    ] == [1, 0, 0]


def test_run_react_agent_resets_no_new_evidence_counter_on_new_evidence(
    monkeypatch, mock_agent_setup
):
    decisions = iter([
        make_action("query one", "call-1"),
        make_action("query two", "call-2"),
        make_action("query three", "call-3"),
        make_action("query four", "call-4"),
    ])
    observations = iter([
        [make_document(chunk_id="chunk-1")],
        [make_document(chunk_id="chunk-1")],
        [make_document(chunk_id="chunk-2")],
        [make_document(chunk_id="chunk-2")],
    ])

    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: next(decisions),
    )
    monkeypatch.setattr(
        react_agent,
        "execute_react_action",
        lambda **kwargs: next(observations),
    )

    result = react_agent.run_react_agent(
        "Find food assistance",
        max_iterations=4,
        max_duplicate_actions=5,
        max_no_new_evidence=2,
    )

    assert result["status"] == "iteration_limit_reached"
    assert [
        item["new_evidence_count"] for item in result["history"]
    ] == [1, 0, 1, 0]


@pytest.mark.parametrize(
    "status",
    ["partially_completed", "not_completed"],
)
def test_run_react_agent_continues_when_goal_is_not_completed(
    monkeypatch, mock_agent_setup, status
):
    decisions = iter([
        make_final("Some information is available."),
        make_final("The missing information is now addressed."),
    ])
    validations = iter([
        {
            "status": status,
            "missing_requirements": ["specific location"],
            "reason": "The location is missing.",
        },
        completed_validation(),
    ])

    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: next(decisions),
    )
    monkeypatch.setattr(
        react_agent,
        "validate_goal_completion",
        lambda **kwargs: next(validations),
    )

    result = react_agent.run_react_agent("Find food assistance")

    assert result["status"] == "completed"
    assert result["iterations"] == 2
    assert len(result["history"]) == 1
    assert result["history"][0]["validation"]["status"] == status


def test_run_react_agent_returns_partial_status_at_iteration_limit(
    monkeypatch, mock_agent_setup
):
    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: make_final("Partial answer."),
    )
    monkeypatch.setattr(
        react_agent,
        "validate_goal_completion",
        lambda **kwargs: {
            "status": "partially_completed",
            "missing_requirements": ["contact details"],
            "reason": "Contact details are unavailable.",
        },
    )

    result = react_agent.run_react_agent(
        "Find food assistance and contact details",
        max_iterations=1,
    )

    assert result["status"] == "partially_completed"
    assert result["missing_requirements"] == ["contact details"]
    assert result["result"] == "Partial answer."


def test_run_react_agent_returns_iteration_limit_without_final_answer(
    monkeypatch, mock_agent_setup
):
    decisions = iter([
        make_action("query one", "call-1"),
        make_action("query two", "call-2"),
    ])

    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: next(decisions),
    )
    monkeypatch.setattr(
        react_agent,
        "execute_react_action",
        lambda **kwargs: [make_document()],
    )

    result = react_agent.run_react_agent(
        "Find food assistance",
        max_iterations=2,
    )

    assert result["status"] == "iteration_limit_reached"
    assert result["iterations"] == 2
    assert result["validation"] is None


def test_run_react_agent_rejects_empty_goal():
    with pytest.raises(ValueError, match="Goal cannot be empty"):
        react_agent.run_react_agent("   ")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_iterations": 0},
        {"max_duplicate_actions": 0},
        {"max_no_new_evidence": 0},
        {"max_iterations": -1},
        {"max_duplicate_actions": 1.5},
        {"max_no_new_evidence": True},
        {"max_iterations": False},
    ],
)
def test_run_react_agent_rejects_invalid_limits(kwargs):
    with pytest.raises(ValueError, match="positive integer"):
        react_agent.run_react_agent(
            "Find food assistance",
            **kwargs,
        )


def test_run_react_agent_initializes_resources_only_once(
    monkeypatch, mock_agent_setup
):
    initialize_calls = []
    monkeypatch.setattr(
        react_agent,
        "initialize_resources",
        lambda: initialize_calls.append(True) or {"resources": True},
    )
    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: make_final(),
    )
    monkeypatch.setattr(
        react_agent,
        "validate_goal_completion",
        lambda **kwargs: completed_validation(),
    )

    react_agent.run_react_agent("Find food assistance")

    assert len(initialize_calls) == 1


def test_run_react_agent_propagates_tool_execution_error(
    monkeypatch, mock_agent_setup
):
    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: make_action(),
    )

    def fail_execution(**kwargs):
        raise RuntimeError("tool execution failed")

    monkeypatch.setattr(
        react_agent,
        "execute_react_action",
        fail_execution,
    )

    with pytest.raises(RuntimeError, match="tool execution failed"):
        react_agent.run_react_agent("Find food assistance")


def test_run_react_agent_propagates_validation_error(
    monkeypatch, mock_agent_setup
):
    monkeypatch.setattr(
        react_agent,
        "get_react_decision",
        lambda **kwargs: make_final(),
    )

    def fail_validation(**kwargs):
        raise RuntimeError("validator unavailable")

    monkeypatch.setattr(
        react_agent,
        "validate_goal_completion",
        fail_validation,
    )

    with pytest.raises(RuntimeError, match="validator unavailable"):
        react_agent.run_react_agent("Find food assistance")
