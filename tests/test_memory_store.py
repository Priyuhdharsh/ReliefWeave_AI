
import pytest

from datetime import datetime, timedelta, timezone

from src.memory.memory_store import MemoryStore


# ==========================================
# FIXTURE
# ==========================================

@pytest.fixture
def memory_store(tmp_path):

    db_path = tmp_path / "test_memory.db"

    return MemoryStore(db_path=db_path)


# ==========================================
# 1. ADD AND RETRIEVE MEMORY
# ==========================================

def test_memory_storage(memory_store):

    memory_id = memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="semantic",
        content="Food assistance information is important.",
        metadata={
            "source": "conversation",
            "topic": "food_assistance"
        }
    )

    assert memory_id is not None

    memory = memory_store.get_memory(
        memory_id=memory_id,
        user_id="user_001",
        agent_id="reliefweave_agent"
    )

    assert memory is not None
    assert memory["content"] == "Food assistance information is important."
    assert memory["memory_type"] == "semantic"
    assert memory["metadata"]["topic"] == "food_assistance"

    print("Memory storage test passed!")


# ==========================================
# 2. LIST MEMORIES
# ==========================================

def test_list_memories(memory_store):

    memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="semantic",
        content="Food assistance information."
    )

    memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="episodic",
        content="Previous conversation about shelter."
    )

    memories = memory_store.list_memories(
        user_id="user_001",
        agent_id="reliefweave_agent"
    )

    assert len(memories) == 2

    print("List memories test passed!")


# ==========================================
# 3. FILTER MEMORIES BY TYPE
# ==========================================

def test_filter_memories_by_type(memory_store):

    memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="semantic",
        content="Food assistance information."
    )

    memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="episodic",
        content="Previous conversation."
    )

    memories = memory_store.list_memories(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="semantic"
    )

    assert len(memories) == 1
    assert memories[0]["memory_type"] == "semantic"

    print("Memory type filtering test passed!")


# ==========================================
# 4. USER ISOLATION
# ==========================================

def test_user_isolation(memory_store):

    memory_id = memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="semantic",
        content="User specific information."
    )

    memory = memory_store.get_memory(
        memory_id=memory_id,
        user_id="user_002",
        agent_id="reliefweave_agent"
    )

    assert memory is None

    print("User isolation test passed!")


# ==========================================
# 5. AGENT ISOLATION
# ==========================================

def test_agent_isolation(memory_store):

    memory_id = memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="semantic",
        content="Agent specific information."
    )

    memory = memory_store.get_memory(
        memory_id=memory_id,
        user_id="user_001",
        agent_id="research_agent"
    )

    assert memory is None

    print("Agent isolation test passed!")


# ==========================================
# 6. UPDATE MEMORY
# ==========================================

def test_update_memory(memory_store):

    memory_id = memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="semantic",
        content="Original memory."
    )

    updated = memory_store.update_memory(
        memory_id=memory_id,
        user_id="user_001",
        agent_id="reliefweave_agent",
        content="Updated memory.",
        metadata={"updated": True}
    )

    assert updated is True

    memory = memory_store.get_memory(
        memory_id=memory_id,
        user_id="user_001",
        agent_id="reliefweave_agent"
    )

    assert memory["content"] == "Updated memory."
    assert memory["metadata"]["updated"] is True

    print("Update memory test passed!")


# ==========================================
# 7. DEACTIVATE MEMORY
# ==========================================

def test_deactivate_memory(memory_store):

    memory_id = memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="semantic",
        content="Memory to deactivate."
    )

    deactivated = memory_store.deactivate_memory(
        memory_id=memory_id,
        user_id="user_001",
        agent_id="reliefweave_agent"
    )

    assert deactivated is True

    memory = memory_store.get_memory(
        memory_id=memory_id,
        user_id="user_001",
        agent_id="reliefweave_agent"
    )

    assert memory is None

    memories = memory_store.list_memories(
        user_id="user_001",
        agent_id="reliefweave_agent"
    )

    assert len(memories) == 0

    print("Deactivate memory test passed!")


# ==========================================
# 8. EXPIRE OLD MEMORIES
# ==========================================

def test_expire_old_memories(memory_store):

    expired_time = (
        datetime.now(timezone.utc) - timedelta(days=1)
    ).isoformat()

    memory_id = memory_store.add_memory(
        user_id="user_001",
        agent_id="reliefweave_agent",
        memory_type="episodic",
        content="This memory has expired.",
        expires_at=expired_time
    )

    expired_count = memory_store.expire_old_memories()

    assert expired_count == 1

    memory = memory_store.get_memory(
        memory_id=memory_id,
        user_id="user_001",
        agent_id="reliefweave_agent"
    )

    assert memory is None

    print("Memory expiration test passed!")


# ==========================================
# 9. INVALID MEMORY CONTENT
# ==========================================

def test_empty_memory_content(memory_store):

    with pytest.raises(ValueError):

        memory_store.add_memory(
            user_id="user_001",
            agent_id="reliefweave_agent",
            memory_type="semantic",
            content=""
        )

    print("Empty memory validation test passed!")


# ==========================================
# 10. INVALID USER ID
# ==========================================

def test_empty_user_id(memory_store):

    with pytest.raises(ValueError):

        memory_store.add_memory(
            user_id="",
            agent_id="reliefweave_agent",
            memory_type="semantic",
            content="Test memory."
        )

    print("User ID validation test passed!")


# ==========================================
# 11. INVALID AGENT ID
# ==========================================

def test_empty_agent_id(memory_store):

    with pytest.raises(ValueError):

        memory_store.add_memory(
            user_id="user_001",
            agent_id="",
            memory_type="semantic",
            content="Test memory."
        )

    print("Agent ID validation test passed!")


# ==========================================
# 12. INVALID MEMORY TYPE
# ==========================================

def test_empty_memory_type(memory_store):

    with pytest.raises(ValueError):

        memory_store.add_memory(
            user_id="user_001",
            agent_id="reliefweave_agent",
            memory_type="",
            content="Test memory."
        )

    print("Memory type validation test passed!")


# ==========================================
# 13. INVALID LIST LIMIT
# ==========================================

def test_invalid_list_limit(memory_store):

    with pytest.raises(ValueError):

        memory_store.list_memories(
            user_id="user_001",
            agent_id="reliefweave_agent",
            limit=0
        )

    print("List limit validation test passed!")
