
import hashlib
import math

import pytest

from langchain_core.embeddings import Embeddings

from src.memory.memory_store import MemoryStore
from src.memory.memory_manager import MemoryManager


# ==========================================
# DETERMINISTIC LOCAL EMBEDDING MODEL
# ==========================================

class LocalTestEmbeddings(Embeddings):

    def __init__(self, dimensions=64):
        self.dimensions = dimensions

    def _embed(self, text):

        vector = [0.0] * self.dimensions

        tokens = text.lower().split()

        for token in tokens:

            digest = hashlib.sha256(
                token.encode("utf-8")
            ).digest()

            index = int.from_bytes(
                digest[:4],
                byteorder="big"
            ) % self.dimensions

            sign = 1.0 if digest[4] % 2 == 0 else -1.0

            vector[index] += sign

        magnitude = math.sqrt(
            sum(value * value for value in vector)
        )

        if magnitude == 0:
            return vector

        return [
            value / magnitude
            for value in vector
        ]

    def embed_documents(self, texts):

        return [
            self._embed(text)
            for text in texts
        ]

    def embed_query(self, text):

        return self._embed(text)


# ==========================================
# FIXTURES
# ==========================================

@pytest.fixture
def integration_environment(tmp_path):

    db_path = tmp_path / "integration_memory.db"

    index_root = tmp_path / "faiss_indexes"

    memory_store = MemoryStore(
        db_path=str(db_path)
    )

    embeddings = LocalTestEmbeddings()

    manager = MemoryManager(
        memory_store=memory_store,
        embedding_model=embeddings,
        index_root=str(index_root),
        similarity_threshold=0.92
    )

    return {
        "db_path": db_path,
        "index_root": index_root,
        "memory_store": memory_store,
        "embeddings": embeddings,
        "manager": manager
    }


def create_manager(environment):

    store = MemoryStore(
        db_path=str(environment["db_path"])
    )

    return MemoryManager(
        memory_store=store,
        embedding_model=environment["embeddings"],
        index_root=str(environment["index_root"]),
        similarity_threshold=0.92
    )


# ==========================================
# REAL FAISS INDEX CREATION
# ==========================================

def test_add_memory_creates_real_faiss_index(
    integration_environment
):

    manager = integration_environment["manager"]

    memory_id = manager.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=(
            "Emergency food distribution centres "
            "provide food assistance."
        )
    )

    index_path = manager.get_index_path(
        "user_1",
        "relief_agent"
    )

    assert memory_id is not None

    assert index_path.exists()

    assert (index_path / "index.faiss").exists()

    assert (index_path / "index.pkl").exists()


# ==========================================
# REAL FAISS RETRIEVAL
# ==========================================

def test_retrieve_memory_using_real_faiss(
    integration_environment
):

    manager = integration_environment["manager"]

    content = (
        "Emergency food distribution centres "
        "provide food assistance."
    )

    manager.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=content
    )

    results = manager.retrieve_memories(
        query=content,
        user_id="user_1",
        agent_id="relief_agent",
        k=3
    )

    assert len(results) >= 1

    assert results[0].page_content == content


# ==========================================
# FAISS PERSISTENCE TESTS
# ==========================================

def test_faiss_index_survives_new_manager_instance(
    integration_environment
):

    manager_1 = integration_environment["manager"]

    content = (
        "Medical assistance is available "
        "at emergency relief centres."
    )

    memory_id = manager_1.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=content
    )

    # Create a completely new manager.
    # It must load the previously persisted FAISS index.

    manager_2 = create_manager(
        integration_environment
    )

    results = manager_2.retrieve_memories(
        query=content,
        user_id="user_1",
        agent_id="relief_agent",
        k=3
    )

    assert len(results) >= 1

    assert results[0].page_content == content

    assert (
        results[0].metadata["memory_id"]
        == memory_id
    )


def test_faiss_index_survives_multiple_restarts(
    integration_environment
):

    manager_1 = integration_environment["manager"]

    first_content = (
        "Food assistance is available."
    )

    second_content = (
        "Emergency shelter is available."
    )

    manager_1.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=first_content
    )

    manager_1.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=second_content
    )

    # First restart

    manager_2 = create_manager(
        integration_environment
    )

    first_results = manager_2.retrieve_memories(
        query=first_content,
        user_id="user_1",
        agent_id="relief_agent",
        k=5
    )

    assert any(
        doc.page_content == first_content
        for doc in first_results
    )

    # Second restart

    manager_3 = create_manager(
        integration_environment
    )

    second_results = manager_3.retrieve_memories(
        query=second_content,
        user_id="user_1",
        agent_id="relief_agent",
        k=5
    )

    assert any(
        doc.page_content == second_content
        for doc in second_results
    )


# ==========================================
# USER ISOLATION
# ==========================================

def test_faiss_indexes_are_isolated_between_users(
    integration_environment
):

    manager = integration_environment["manager"]

    user_1_content = (
        "User one prefers emergency food assistance."
    )

    user_2_content = (
        "User two prefers medical assistance."
    )

    manager.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=user_1_content
    )

    manager.add_memory(
        user_id="user_2",
        agent_id="relief_agent",
        memory_type="semantic",
        content=user_2_content
    )

    user_1_results = manager.retrieve_memories(
        query=user_2_content,
        user_id="user_1",
        agent_id="relief_agent",
        k=5
    )

    user_2_results = manager.retrieve_memories(
        query=user_2_content,
        user_id="user_2",
        agent_id="relief_agent",
        k=5
    )

    assert all(
        doc.metadata["user_id"] == "user_1"
        for doc in user_1_results
    )

    assert any(
        doc.page_content == user_2_content
        for doc in user_2_results
    )


# ==========================================
# AGENT ISOLATION
# ==========================================

def test_faiss_indexes_are_isolated_between_agents(
    integration_environment
):

    manager = integration_environment["manager"]

    food_content = (
        "Food distribution centres provide food."
    )

    medical_content = (
        "Medical centres provide healthcare."
    )

    manager.add_memory(
        user_id="user_1",
        agent_id="food_agent",
        memory_type="semantic",
        content=food_content
    )

    manager.add_memory(
        user_id="user_1",
        agent_id="medical_agent",
        memory_type="semantic",
        content=medical_content
    )

    food_results = manager.retrieve_memories(
        query=medical_content,
        user_id="user_1",
        agent_id="food_agent",
        k=5
    )

    medical_results = manager.retrieve_memories(
        query=medical_content,
        user_id="user_1",
        agent_id="medical_agent",
        k=5
    )

    assert all(
        doc.metadata["agent_id"] == "food_agent"
        for doc in food_results
    )

    assert any(
        doc.page_content == medical_content
        for doc in medical_results
    )


# ==========================================
# MEMORY TYPE FILTERING
# ==========================================

def test_retrieval_respects_memory_type(
    integration_environment
):

    manager = integration_environment["manager"]

    content = (
        "Emergency food assistance is available."
    )

    manager.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=content
    )

    results = manager.retrieve_memories(
        query=content,
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="episodic",
        k=5
    )

    assert results == []


# ==========================================
# EXACT DUPLICATE HANDLING
# ==========================================

def test_exact_duplicate_does_not_create_second_memory(
    integration_environment
):

    manager = integration_environment["manager"]

    content = (
        "Emergency food assistance is available."
    )

    first_id = manager.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=content
    )

    second_id = manager.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=content.upper()
    )

    memories = (
        integration_environment["memory_store"].list_memories(
            user_id="user_1",
            agent_id="relief_agent"
        )
    )

    assert first_id == second_id

    assert len(memories) == 1


# ==========================================
# UPDATE + FAISS REBUILD
# ==========================================

def test_update_memory_rebuilds_faiss_index(
    integration_environment
):

    manager = integration_environment["manager"]

    original_content = (
        "Food assistance is available."
    )

    updated_content = (
        "Emergency medical assistance is available."
    )

    memory_id = manager.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=original_content
    )

    result = manager.update_memory(
        memory_id=memory_id,
        user_id="user_1",
        agent_id="relief_agent",
        content=updated_content
    )

    assert result is True

    new_manager = create_manager(
        integration_environment
    )

    results = new_manager.retrieve_memories(
        query=updated_content,
        user_id="user_1",
        agent_id="relief_agent",
        k=5
    )

    assert any(
        doc.page_content == updated_content
        for doc in results
    )

    assert all(
        doc.page_content != original_content
        for doc in results
    )


# ==========================================
# DEACTIVATION + FAISS REBUILD
# ==========================================

def test_deactivate_memory_removes_it_from_retrieval(
    integration_environment
):

    manager = integration_environment["manager"]

    content = (
        "Emergency shelter services are available."
    )

    memory_id = manager.add_memory(
        user_id="user_1",
        agent_id="relief_agent",
        memory_type="semantic",
        content=content
    )

    result = manager.deactivate_memory(
        memory_id=memory_id,
        user_id="user_1",
        agent_id="relief_agent"
    )

    assert result is True

    new_manager = create_manager(
        integration_environment
    )

    results = new_manager.retrieve_memories(
        query=content,
        user_id="user_1",
        agent_id="relief_agent",
        k=5
    )

    assert all(
        doc.metadata["memory_id"] != memory_id
        for doc in results
    )


# ==========================================
# INDEX REBUILD TEST
# ==========================================

def test_refresh_index_persists_all_active_memories(
    integration_environment
):

    manager = integration_environment["manager"]

    contents = [
        "Food assistance is available.",
        "Medical assistance is available.",
        "Emergency shelter is available."
    ]

    for content in contents:

        manager.add_memory(
            user_id="user_1",
            agent_id="relief_agent",
            memory_type="semantic",
            content=content
        )

    manager.refresh_memory_index(
        user_id="user_1",
        agent_id="relief_agent"
    )

    new_manager = create_manager(
        integration_environment
    )

    for content in contents:

        results = new_manager.retrieve_memories(
            query=content,
            user_id="user_1",
            agent_id="relief_agent",
            k=5
        )

        assert any(
            doc.page_content == content
            for doc in results
        )
