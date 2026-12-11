
from langchain_core.documents import Document

from src.memory.memory_store import MemoryStore
from src.retrieval.vector_store import (
    create_vector_store,
    similarity_search
)


class MemoryRetriever:

    # ==========================================
    # INITIALIZATION
    # ==========================================

    def __init__(self, memory_store=None):

        self.memory_store = memory_store or MemoryStore()

    # ==========================================
    # CONVERT MEMORIES INTO DOCUMENTS
    # ==========================================

    @staticmethod
    def memories_to_documents(memories):

        documents = []

        for memory in memories:

            document = Document(
                page_content=memory["content"],
                metadata={
                    "memory_id": memory["memory_id"],
                    "user_id": memory["user_id"],
                    "agent_id": memory["agent_id"],
                    "memory_type": memory["memory_type"],
                    "created_at": memory["created_at"],
                    "updated_at": memory["updated_at"],
                    "custom_metadata": memory["metadata"]
                }
            )

            documents.append(document)

        return documents

    # ==========================================
    # RETRIEVE SEMANTICALLY RELEVANT MEMORIES
    # ==========================================

    def retrieve_memories(
        self,
        query,
        user_id,
        agent_id,
        k=5,
        memory_type=None
    ):

        if not query or not query.strip():
            raise ValueError("Query cannot be empty.")

        if k < 1:
            raise ValueError("k must be positive.")

        # Step 1: Fetch active memories from SQLite

        memories = self.memory_store.list_memories(
            user_id=user_id,
            agent_id=agent_id,
            memory_type=memory_type,
            limit=10000
        )

        if not memories:
            return []

        # Step 2: Convert memories into LangChain Documents

        documents = self.memories_to_documents(memories)

        # Step 3: Create a scoped FAISS vector store

        vector_store = create_vector_store(documents)

        # Step 4: Perform semantic similarity search

        results = similarity_search(
            vector_store=vector_store,
            query=query,
            k=min(k, len(documents))
        )

        return results
