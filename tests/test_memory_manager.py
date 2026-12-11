
import pytest

from pathlib import Path
from unittest.mock import MagicMock

from langchain_core.documents import Document

from src.memory.memory_store import MemoryStore
from src.memory.memory_manager import MemoryManager


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture
def memory_store(tmp_path):

    db_path = tmp_path / "test_memory.db"

    return MemoryStore(db_path=str(db_path))


@pytest.fixture
def embedding_model():

    model = MagicMock()

    model.embed_query.return_value = [1.0, 0.0, 0.0]

    model.embed_documents.side_effect = lambda texts: [
        [1.0, 0.0, 0.0]
        for _ in texts
    ]

    return model


@pytest.fixture
def memory_manager(
    memory_store,
    embedding_model,
    tmp_path
):

    return MemoryManager(
        memory_store=memory_store,
        embedding_model=embedding_model,
        index_root=str(tmp_path / "faiss"),
        similarity_threshold=0.92
    )


@pytest.fixture
def sample_memory(memory_store):

    return memory_store.add_memory(
        user_id="user_1",
        agent_id="agent_1",
        memory_type="semantic",
        content="Emergency food distribution centres provide food."
    )


# ==========================================
# VALIDATION TESTS
# ==========================================

def test_invalid_similarity_threshold(
    memory_store,
    embedding_model,
    tmp_path
):

    with pytest.raises(ValueError):

        MemoryManager(
            memory_store=memory_store,
            embedding_model=embedding_model,
            index_root=str(tmp_path / "faiss"),
            similarity_threshold=1.5
        )


def test_empty_user_id(memory_manager):

    with pytest.raises(ValueError):

        memory_manager.get_scope_key(
            "",
            "agent_1"
        )


def test_empty_agent_id(memory_manager):

    with pytest.raises(ValueError):

        memory_manager.get_scope_key(
            "user_1",
            ""
        )


def test_empty_memory_content(memory_manager):

    with pytest.raises(ValueError):

        memory_manager.normalize_content("   ")


# ==========================================
# NORMALIZATION TESTS
# ==========================================

def test_normalize_content(memory_manager):

    result = memory_manager.normalize_content(
        "  Emergency   FOOD   distribution  "
    )

    assert result == "emergency food distribution"


def test_normalize_content_case_insensitive(memory_manager):

    first = memory_manager.normalize_content(
        "Emergency Food"
    )

    second = memory_manager.normalize_content(
        "EMERGENCY FOOD"
    )

    assert first == second


# ==========================================
# USER + AGENT SCOPE TESTS
# ==========================================

def test_different_users_get_different_indexes(
    memory_manager
):

    user_1_path = memory_manager.get_index_path(
        "user_1",
        "agent_1"
    )

    user_2_path = memory_manager.get_index_path(
        "user_2",
        "agent_1"
    )

    assert user_1_path != user_2_path


def test_different_agents_get_different_indexes(
    memory_manager
):

    agent_1_path = memory_manager.get_index_path(
        "user_1",
        "agent_1"
    )

    agent_2_path = memory_manager.get_index_path(
        "user_1",
        "agent_2"
    )

    assert agent_1_path != agent_2_path


def test_scope_key_is_deterministic(memory_manager):

    first = memory_manager.get_scope_key(
        "user_1",
        "agent_1"
    )

    second = memory_manager.get_scope_key(
        "user_1",
        "agent_1"
    )

    assert first == second


# ==========================================
# DOCUMENT CONVERSION TESTS
# ==========================================

def test_memory_to_document(memory_manager):

    memory = {
        "memory_id": "memory_1",
        "user_id": "user_1",
        "agent_id": "agent_1",
        "memory_type": "semantic",
        "content": "Emergency food assistance is available.",
        "created_at": "2026-12-11T10:00:00+00:00",
        "updated_at": "2026-12-11T10:00:00+00:00",
        "metadata": {"source": "test"}
    }

    document = memory_manager.memory_to_document(memory)

    assert isinstance(document, Document)

    assert document.page_content == memory["content"]

    assert document.metadata["memory_id"] == "memory_1"

    assert document.metadata["user_id"] == "user_1"

    assert document.metadata["agent_id"] == "agent_1"

    assert document.metadata["memory_type"] == "semantic"


# ==========================================
# EXACT DUPLICATE TESTS
# ==========================================

def test_find_exact_duplicate_returns_memory(
    memory_manager,
    sample_memory
):

    result = memory_manager.find_exact_duplicate(
        user_id="user_1",
        agent_id="agent_1",
        content="Emergency food distribution centres provide food.",
        memory_type="semantic"
    )

    assert result is not None

    assert result["memory_id"] == sample_memory


def test_find_exact_duplicate_is_case_insensitive(
    memory_manager,
    sample_memory
):

    result = memory_manager.find_exact_duplicate(
        user_id="user_1",
        agent_id="agent_1",
        content="EMERGENCY FOOD DISTRIBUTION CENTRES PROVIDE FOOD.",
        memory_type="semantic"
    )

    assert result is not None

    assert result["memory_id"] == sample_memory


def test_find_exact_duplicate_handles_whitespace(
    memory_manager,
    sample_memory
):

    result = memory_manager.find_exact_duplicate(
        user_id="user_1",
        agent_id="agent_1",
        content="Emergency   food distribution centres provide food.",
        memory_type="semantic"
    )

    assert result is not None

    assert result["memory_id"] == sample_memory


def test_find_exact_duplicate_returns_none_for_new_memory(
    memory_manager
):

    result = memory_manager.find_exact_duplicate(
        user_id="user_1",
        agent_id="agent_1",
        content="Medical assistance is available."
    )

    assert result is None


def test_exact_duplicate_respects_user_scope(
    memory_manager,
    sample_memory
):

    result = memory_manager.find_exact_duplicate(
        user_id="user_2",
        agent_id="agent_1",
        content="Emergency food distribution centres provide food."
    )

    assert result is None


def test_exact_duplicate_respects_agent_scope(
    memory_manager,
    sample_memory
):

    result = memory_manager.find_exact_duplicate(
        user_id="user_1",
        agent_id="agent_2",
        content="Emergency food distribution centres provide food."
    )

    assert result is None


def test_exact_duplicate_respects_memory_type(
    memory_manager,
    sample_memory
):

    result = memory_manager.find_exact_duplicate(
        user_id="user_1",
        agent_id="agent_1",
        content="Emergency food distribution centres provide food.",
        memory_type="episodic"
    )

    assert result is None


# ==========================================
# COSINE / DISTANCE TESTS
# ==========================================

def test_distance_to_similarity_identical_vectors(
    memory_manager
):

    similarity = memory_manager.distance_to_similarity(0.0)

    assert similarity == pytest.approx(1.0)


def test_distance_to_similarity_orthogonal_vectors(
    memory_manager
):

    similarity = memory_manager.distance_to_similarity(2.0)

    assert similarity == pytest.approx(0.0)


def test_distance_to_similarity_opposite_vectors(
    memory_manager
):

    similarity = memory_manager.distance_to_similarity(4.0)

    assert similarity == pytest.approx(-1.0)


# ==========================================
# SEMANTIC DUPLICATE TESTS
# ==========================================

def test_semantic_duplicate_detected(
    memory_manager,
    sample_memory,
    monkeypatch
):

    document = Document(
        page_content="Emergency food distribution centres provide food.",
        metadata={
            "memory_id": sample_memory,
            "user_id": "user_1",
            "agent_id": "agent_1",
            "memory_type": "semantic"
        }
    )

    vector_store = MagicMock()

    vector_store.similarity_search_with_score.return_value = [
        (document, 0.1)
    ]

    monkeypatch.setattr(
        memory_manager,
        "load_index",
        lambda user_id, agent_id: vector_store
    )

    result = memory_manager.find_semantic_duplicate(
        user_id="user_1",
        agent_id="agent_1",
        content="Where can people receive food assistance?",
        memory_type="semantic"
    )

    assert result is not None

    assert result["memory"]["memory_id"] == sample_memory

    assert result["similarity"] == pytest.approx(0.95)


def test_semantic_duplicate_rejected_below_threshold(
    memory_manager,
    sample_memory,
    monkeypatch
):

    document = Document(
        page_content="Emergency food distribution centres provide food.",
        metadata={
            "memory_id": sample_memory,
            "user_id": "user_1",
            "agent_id": "agent_1",
            "memory_type": "semantic"
        }
    )

    vector_store = MagicMock()

    vector_store.similarity_search_with_score.return_value = [
        (document, 0.5)
    ]

    monkeypatch.setattr(
        memory_manager,
        "load_index",
        lambda user_id, agent_id: vector_store
    )

    result = memory_manager.find_semantic_duplicate(
        user_id="user_1",
        agent_id="agent_1",
        content="Completely different information.",
        memory_type="semantic"
    )

    assert result is None


def test_semantic_duplicate_respects_user_scope(
    memory_manager,
    monkeypatch
):

    document = Document(
        page_content="Another user's memory",
        metadata={
            "memory_id": "memory_1",
            "user_id": "user_2",
            "agent_id": "agent_1",
            "memory_type": "semantic"
        }
    )

    vector_store = MagicMock()

    vector_store.similarity_search_with_score.return_value = [
        (document, 0.01)
    ]

    monkeypatch.setattr(
        memory_manager,
        "load_index",
        lambda user_id, agent_id: vector_store
    )

    result = memory_manager.find_semantic_duplicate(
        user_id="user_1",
        agent_id="agent_1",
        content="Some new memory"
    )

    assert result is None


def test_semantic_duplicate_with_missing_index(
    memory_manager,
    monkeypatch
):

    monkeypatch.setattr(
        memory_manager,
        "load_index",
        lambda user_id, agent_id: None
    )

    result = memory_manager.find_semantic_duplicate(
        user_id="user_1",
        agent_id="agent_1",
        content="Emergency food assistance."
    )

    assert result is None


# ==========================================
# ADD MEMORY TESTS
# ==========================================

def test_add_memory_creates_new_memory(
    memory_manager,
    memory_store,
    monkeypatch
):

    monkeypatch.setattr(
        memory_manager,
        "load_index",
        lambda user_id, agent_id: None
    )

    monkeypatch.setattr(
        memory_manager,
        "rebuild_index",
        lambda user_id, agent_id: None
    )

    monkeypatch.setattr(
        memory_manager,
        "save_index",
        lambda vector_store, user_id, agent_id: None
    )

    monkeypatch.setattr(
        "src.memory.memory_manager.FAISS.from_documents",
        lambda documents, embeddings, ids, normalize_L2: MagicMock()
    )

    memory_id = memory_manager.add_memory(
        user_id="user_1",
        agent_id="agent_1",
        memory_type="semantic",
        content="Emergency medical assistance is available."
    )

    saved_memory = memory_store.get_memory(
        memory_id=memory_id,
        user_id="user_1",
        agent_id="agent_1"
    )

    assert saved_memory is not None

    assert saved_memory["content"] == (
        "Emergency medical assistance is available."
    )


def test_add_memory_returns_existing_exact_duplicate(
    memory_manager,
    memory_store,
    sample_memory,
    monkeypatch
):

    monkeypatch.setattr(
        memory_manager,
        "load_index",
        lambda user_id, agent_id: None
    )

    memory_id = memory_manager.add_memory(
        user_id="user_1",
        agent_id="agent_1",
        memory_type="semantic",
        content="Emergency food distribution centres provide food."
    )

    memories = memory_store.list_memories(
        user_id="user_1",
        agent_id="agent_1"
    )

    assert memory_id == sample_memory

    assert len(memories) == 1


# ==========================================
# RETRIEVAL TESTS
# ==========================================

def test_retrieve_memories_empty_index(
    memory_manager,
    monkeypatch
):

    monkeypatch.setattr(
        memory_manager,
        "load_index",
        lambda user_id, agent_id: None
    )

    monkeypatch.setattr(
        memory_manager,
        "rebuild_index",
        lambda user_id, agent_id: None
    )

    results = memory_manager.retrieve_memories(
        query="Where can families get food?",
        user_id="user_1",
        agent_id="agent_1"
    )

    assert results == []


def test_retrieve_memories_rejects_empty_query(
    memory_manager
):

    with pytest.raises(ValueError):

        memory_manager.retrieve_memories(
            query=" ",
            user_id="user_1",
            agent_id="agent_1"
        )


def test_retrieve_memories_rejects_invalid_k(
    memory_manager
):

    with pytest.raises(ValueError):

        memory_manager.retrieve_memories(
            query="food assistance",
            user_id="user_1",
            agent_id="agent_1",
            k=0
        )


def test_retrieve_memories_checks_sqlite_activity(
    memory_manager,
    memory_store,
    sample_memory,
    monkeypatch
):

    document = Document(
        page_content="Emergency food distribution centres provide food.",
        metadata={
            "memory_id": sample_memory,
            "user_id": "user_1",
            "agent_id": "agent_1",
            "memory_type": "semantic"
        }
    )

    vector_store = MagicMock()

    vector_store.similarity_search.return_value = [
        document
    ]

    monkeypatch.setattr(
        memory_manager,
        "load_index",
        lambda user_id, agent_id: vector_store
    )

    results = memory_manager.retrieve_memories(
        query="food assistance",
        user_id="user_1",
        agent_id="agent_1"
    )

    assert len(results) == 1

    assert results[0].metadata["memory_id"] == sample_memory


def test_retrieve_memories_excludes_inactive_memory(
    memory_manager,
    memory_store,
    sample_memory,
    monkeypatch
):

    memory_store.deactivate_memory(
        memory_id=sample_memory,
        user_id="user_1",
        agent_id="agent_1"
    )

    document = Document(
        page_content="Emergency food distribution centres provide food.",
        metadata={
            "memory_id": sample_memory,
            "user_id": "user_1",
            "agent_id": "agent_1",
            "memory_type": "semantic"
        }
    )

    vector_store = MagicMock()

    vector_store.similarity_search.return_value = [
        document
    ]

    monkeypatch.setattr(
        memory_manager,
        "load_index",
        lambda user_id, agent_id: vector_store
    )

    results = memory_manager.retrieve_memories(
        query="food assistance",
        user_id="user_1",
        agent_id="agent_1"
    )

    assert results == []


# ==========================================
# UPDATE MEMORY TESTS
# ==========================================

def test_update_memory_success(
    memory_manager,
    memory_store,
    sample_memory,
    monkeypatch
):

    rebuild_mock = MagicMock()

    monkeypatch.setattr(
        memory_manager,
        "rebuild_index",
        rebuild_mock
    )

    result = memory_manager.update_memory(
        memory_id=sample_memory,
        user_id="user_1",
        agent_id="agent_1",
        content="Updated emergency food assistance information."
    )

    updated_memory = memory_store.get_memory(
        memory_id=sample_memory,
        user_id="user_1",
        agent_id="agent_1"
    )

    assert result is True

    assert updated_memory["content"] == (
        "Updated emergency food assistance information."
    )

    rebuild_mock.assert_called_once_with(
        "user_1",
        "agent_1"
    )


def test_update_memory_respects_user_scope(
    memory_manager,
    sample_memory,
    monkeypatch
):

    rebuild_mock = MagicMock()

    monkeypatch.setattr(
        memory_manager,
        "rebuild_index",
        rebuild_mock
    )

    result = memory_manager.update_memory(
        memory_id=sample_memory,
        user_id="user_2",
        agent_id="agent_1",
        content="Unauthorized update."
    )

    assert result is False

    rebuild_mock.assert_not_called()


# ==========================================
# DEACTIVATE MEMORY TESTS
# ==========================================

def test_deactivate_memory_success(
    memory_manager,
    memory_store,
    sample_memory,
    monkeypatch
):

    rebuild_mock = MagicMock()

    monkeypatch.setattr(
        memory_manager,
        "rebuild_index",
        rebuild_mock
    )

    result = memory_manager.deactivate_memory(
        memory_id=sample_memory,
        user_id="user_1",
        agent_id="agent_1"
    )

    assert result is True

    assert memory_store.get_memory(
        memory_id=sample_memory,
        user_id="user_1",
        agent_id="agent_1"
    ) is None

    rebuild_mock.assert_called_once_with(
        "user_1",
        "agent_1"
    )


# ==========================================
# CONSOLIDATION TESTS
# ==========================================

def test_consolidate_memories(
    memory_manager,
    memory_store,
    monkeypatch
):

    first_id = memory_store.add_memory(
        user_id="user_1",
        agent_id="agent_1",
        memory_type="semantic",
        content="Food assistance is available at relief centres."
    )

    second_id = memory_store.add_memory(
        user_id="user_1",
        agent_id="agent_1",
        memory_type="semantic",
        content="Families can receive food supplies."
    )

    monkeypatch.setattr(
        memory_manager,
        "rebuild_index",
        lambda user_id, agent_id: None
    )

    primary_id = memory_manager.consolidate_memories(
        user_id="user_1",
        agent_id="agent_1",
        memory_ids=[first_id, second_id]
    )

    primary_memory = memory_store.get_memory(
        memory_id=primary_id,
        user_id="user_1",
        agent_id="agent_1"
    )

    secondary_memory = memory_store.get_memory(
        memory_id=second_id,
        user_id="user_1",
        agent_id="agent_1"
    )

    assert primary_id == first_id

    assert "Food assistance" in primary_memory["content"]

    assert "Families can receive" in primary_memory["content"]

    assert secondary_memory is None


def test_consolidate_memories_with_custom_content(
    memory_manager,
    memory_store,
    monkeypatch
):

    first_id = memory_store.add_memory(
        user_id="user_1",
        agent_id="agent_1",
        memory_type="semantic",
        content="Food assistance is available."
    )

    second_id = memory_store.add_memory(
        user_id="user_1",
        agent_id="agent_1",
        memory_type="semantic",
        content="Shelter assistance is available."
    )

    monkeypatch.setattr(
        memory_manager,
        "rebuild_index",
        lambda user_id, agent_id: None
    )

    memory_manager.consolidate_memories(
        user_id="user_1",
        agent_id="agent_1",
        memory_ids=[first_id, second_id],
        consolidated_content=(
            "Relief centres provide food and shelter assistance."
        )
    )

    primary_memory = memory_store.get_memory(
        memory_id=first_id,
        user_id="user_1",
        agent_id="agent_1"
    )

    assert primary_memory["content"] == (
        "Relief centres provide food and shelter assistance."
    )


def test_consolidation_requires_two_memories(
    memory_manager
):

    with pytest.raises(ValueError):

        memory_manager.consolidate_memories(
            user_id="user_1",
            agent_id="agent_1",
            memory_ids=["memory_1"]
        )


def test_consolidation_rejects_duplicate_ids(
    memory_manager
):

    with pytest.raises(ValueError):

        memory_manager.consolidate_memories(
            user_id="user_1",
            agent_id="agent_1",
            memory_ids=["memory_1", "memory_1"]
        )


def test_consolidation_rejects_different_memory_types(
    memory_manager,
    memory_store
):

    first_id = memory_store.add_memory(
        user_id="user_1",
        agent_id="agent_1",
        memory_type="semantic",
        content="Food assistance is available."
    )

    second_id = memory_store.add_memory(
        user_id="user_1",
        agent_id="agent_1",
        memory_type="episodic",
        content="A family received food assistance."
    )

    with pytest.raises(ValueError):

        memory_manager.consolidate_memories(
            user_id="user_1",
            agent_id="agent_1",
            memory_ids=[first_id, second_id]
        )


def test_consolidation_rejects_other_users_memory(
    memory_manager,
    memory_store
):

    memory_id = memory_store.add_memory(
        user_id="user_2",
        agent_id="agent_1",
        memory_type="semantic",
        content="Private memory."
    )

    with pytest.raises(ValueError):

        memory_manager.consolidate_memories(
            user_id="user_1",
            agent_id="agent_1",
            memory_ids=[memory_id, "another_memory"]
        )


# ==========================================
# LIFECYCLE TESTS
# ==========================================

def test_cleanup_expired_memories(
    memory_manager,
    monkeypatch
):

    monkeypatch.setattr(
        memory_manager.memory_store,
        "expire_old_memories",
        lambda: 2
    )

    result = memory_manager.cleanup_expired_memories()

    assert result == 2


def test_cleanup_expired_memories_rebuilds_scope(
    memory_manager,
    monkeypatch
):

    rebuild_mock = MagicMock()

    monkeypatch.setattr(
        memory_manager.memory_store,
        "expire_old_memories",
        lambda: 1
    )

    monkeypatch.setattr(
        memory_manager,
        "rebuild_index",
        rebuild_mock
    )

    result = memory_manager.cleanup_expired_memories(
        user_id="user_1",
        agent_id="agent_1"
    )

    assert result == 1

    rebuild_mock.assert_called_once_with(
        "user_1",
        "agent_1"
    )


def test_cleanup_requires_both_scope_values(
    memory_manager
):

    with pytest.raises(ValueError):

        memory_manager.cleanup_expired_memories(
            user_id="user_1"
        )


# ==========================================
# INDEX REFRESH TEST
# ==========================================

def test_refresh_memory_index(
    memory_manager,
    monkeypatch
):

    rebuild_mock = MagicMock(
        return_value="rebuilt_index"
    )

    monkeypatch.setattr(
        memory_manager,
        "rebuild_index",
        rebuild_mock
    )

    result = memory_manager.refresh_memory_index(
        user_id="user_1",
        agent_id="agent_1"
    )

    assert result == "rebuilt_index"

    rebuild_mock.assert_called_once_with(
        "user_1",
        "agent_1"
    )
