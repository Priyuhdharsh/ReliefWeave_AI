
import pytest

from unittest.mock import MagicMock

from langchain_core.documents import Document

from src.memory.memory_retriever import MemoryRetriever


# ==========================================
# FIXTURE
# ==========================================

@pytest.fixture
def mock_memory_store():

    return MagicMock()


@pytest.fixture
def memory_retriever(mock_memory_store):

    return MemoryRetriever(
        memory_store=mock_memory_store
    )


# ==========================================
# SAMPLE MEMORY DATA
# ==========================================

@pytest.fixture
def sample_memories():

    return [
        {
            "memory_id": "memory_001",
            "user_id": "user_001",
            "agent_id": "reliefweave_agent",
            "memory_type": "semantic",
            "content": "Food assistance is available for families.",
            "created_at": "2026-12-11T10:00:00+00:00",
            "updated_at": "2026-12-11T10:00:00+00:00",
            "metadata": {
                "topic": "food_assistance"
            }
        },
        {
            "memory_id": "memory_002",
            "user_id": "user_001",
            "agent_id": "reliefweave_agent",
            "memory_type": "episodic",
            "content": "The user previously asked about shelter support.",
            "created_at": "2026-12-11T10:05:00+00:00",
            "updated_at": "2026-12-11T10:05:00+00:00",
            "metadata": {
                "topic": "shelter"
            }
        }
    ]


# ==========================================
# 1. TEST MEMORY TO DOCUMENT CONVERSION
# ==========================================

def test_memories_to_documents(sample_memories):

    documents = MemoryRetriever.memories_to_documents(
        sample_memories
    )

    assert len(documents) == 2

    assert isinstance(documents[0], Document)

    assert (
        documents[0].page_content
        == "Food assistance is available for families."
    )

    assert documents[0].metadata["memory_id"] == "memory_001"

    assert (
        documents[0].metadata["custom_metadata"]["topic"]
        == "food_assistance"
    )

    print("Memory to document conversion test passed!")


# ==========================================
# 2. TEST EMPTY MEMORY CONVERSION
# ==========================================

def test_empty_memories_to_documents():

    documents = MemoryRetriever.memories_to_documents([])

    assert documents == []

    print("Empty memory conversion test passed!")


# ==========================================
# 3. TEST SEMANTIC MEMORY RETRIEVAL
# ==========================================

def test_retrieve_memories(
    memory_retriever,
    mock_memory_store,
    sample_memories,
    monkeypatch
):

    mock_memory_store.list_memories.return_value = sample_memories

    expected_results = [
        Document(
            page_content="Food assistance is available for families.",
            metadata={"memory_id": "memory_001"}
        )
    ]

    mock_create_vector_store = MagicMock(
        return_value=MagicMock()
    )

    mock_similarity_search = MagicMock(
        return_value=expected_results
    )

    monkeypatch.setattr(
        "src.memory.memory_retriever.create_vector_store",
        mock_create_vector_store
    )

    monkeypatch.setattr(
        "src.memory.memory_retriever.similarity_search",
        mock_similarity_search
    )

    results = memory_retriever.retrieve_memories(
        query="What food assistance was discussed?",
        user_id="user_001",
        agent_id="reliefweave_agent",
        k=1
    )

    assert len(results) == 1

    assert (
        results[0].page_content
        == "Food assistance is available for families."
    )

    mock_memory_store.list_memories.assert_called_once_with(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type=None,
        limit=10000
    )

    mock_create_vector_store.assert_called_once()

    mock_similarity_search.assert_called_once()

    print("Semantic memory retrieval test passed!")


# ==========================================
# 4. TEST USER AND AGENT SCOPE
# ==========================================

def test_memory_scope(
    memory_retriever,
    mock_memory_store,
    monkeypatch
):

    mock_memory_store.list_memories.return_value = []

    results = memory_retriever.retrieve_memories(
        query="Find previous food assistance details",
        user_id="user_002",
        agent_id="research_agent"
    )

    assert results == []

    mock_memory_store.list_memories.assert_called_once_with(
        user_id="user_002",
        agent_id="research_agent",
        memory_type=None,
        limit=10000
    )

    print("Memory scope test passed!")


# ==========================================
# 5. TEST EMPTY MEMORY DATABASE
# ==========================================

def test_retrieve_when_no_memories_exist(
    memory_retriever,
    mock_memory_store,
    monkeypatch
):

    mock_memory_store.list_memories.return_value = []

    results = memory_retriever.retrieve_memories(
        query="Find previous conversation",
        user_id="user_001",
        agent_id="reliefweave_agent"
    )

    assert results == []

    print("Empty memory retrieval test passed!")


# ==========================================
# 6. TEST MEMORY TYPE FILTER
# ==========================================

def test_retrieve_by_memory_type(
    memory_retriever,
    mock_memory_store
):

    mock_memory_store.list_memories.return_value = []

    results = memory_retriever.retrieve_memories(
        query="Find previous experiences",
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="episodic"
    )

    assert results == []

    mock_memory_store.list_memories.assert_called_once_with(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="episodic",
        limit=10000
    )

    print("Memory type filter test passed!")


# ==========================================
# 7. TEST EMPTY QUERY VALIDATION
# ==========================================

def test_empty_query_validation(memory_retriever):

    with pytest.raises(ValueError):

        memory_retriever.retrieve_memories(
            query="",
            user_id="user_001",
            agent_id="reliefweave_agent"
        )

    print("Empty query validation test passed!")


# ==========================================
# 8. TEST INVALID TOP K
# ==========================================

def test_invalid_k_validation(memory_retriever):

    with pytest.raises(ValueError):

        memory_retriever.retrieve_memories(
            query="Find relevant memories",
            user_id="user_001",
            agent_id="reliefweave_agent",
            k=0
        )

    print("Invalid k validation test passed!")
