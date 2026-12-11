
import hashlib
import shutil

from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

from src.memory.memory_store import MemoryStore
from src.ingestion.embedder import get_embedding_model


class MemoryManager:

    def __init__(
        self,
        memory_store=None,
        embedding_model=None,
        index_root="data/memory/faiss",
        similarity_threshold=0.92,
        consolidation_fn=None,
        search_fetch_k=20
    ):

        if not 0 < similarity_threshold <= 1:
            raise ValueError(
                "similarity_threshold must be between 0 and 1."
            )

        if search_fetch_k < 1:
            raise ValueError(
                "search_fetch_k must be positive."
            )

        self.memory_store = memory_store or MemoryStore()

        self.embedding_model = (
            embedding_model or get_embedding_model()
        )

        self.index_root = Path(index_root)

        self.index_root.mkdir(
            parents=True,
            exist_ok=True
        )

        self.similarity_threshold = similarity_threshold
        self.consolidation_fn = consolidation_fn
        self.search_fetch_k = search_fetch_k

        # Cache indexes loaded during this process.
        self.index_cache = {}

    # ==========================================
    # VALIDATION
    # ==========================================

    @staticmethod
    def validate_scope(user_id, agent_id):

        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("user_id cannot be empty.")

        if not isinstance(agent_id, str) or not agent_id.strip():
            raise ValueError("agent_id cannot be empty.")

    @staticmethod
    def normalize_content(content):

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Memory content cannot be empty.")

        return " ".join(content.split()).casefold()

    # ==========================================
    # USER + AGENT INDEX PATH
    # ==========================================

    def get_scope_key(self, user_id, agent_id):

        self.validate_scope(user_id, agent_id)

        scope = f"{user_id}:{agent_id}"

        return hashlib.sha256(
            scope.encode("utf-8")
        ).hexdigest()

    def get_index_path(self, user_id, agent_id):

        scope_key = self.get_scope_key(
            user_id,
            agent_id
        )

        return self.index_root / scope_key

    # ==========================================
    # MEMORY TO DOCUMENT
    # ==========================================

    @staticmethod
    def memory_to_document(memory):

        return Document(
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

    # ==========================================
    # LOAD PERSISTENT FAISS INDEX
    # ==========================================

    def load_index(self, user_id, agent_id):

        self.validate_scope(user_id, agent_id)

        scope_key = self.get_scope_key(
            user_id,
            agent_id
        )

        if scope_key in self.index_cache:
            return self.index_cache[scope_key]

        index_path = self.get_index_path(
            user_id,
            agent_id
        )

        index_file = index_path / "index.faiss"

        if not index_file.exists():
            return None

        vector_store = FAISS.load_local(
            str(index_path),
            embeddings=self.embedding_model,
            allow_dangerous_deserialization=True,
            normalize_L2=True
        )

        self.index_cache[scope_key] = vector_store

        return vector_store

    # ==========================================
    # SAVE PERSISTENT FAISS INDEX
    # ==========================================

    def save_index(
        self,
        vector_store,
        user_id,
        agent_id
    ):

        index_path = self.get_index_path(
            user_id,
            agent_id
        )

        index_path.mkdir(
            parents=True,
            exist_ok=True
        )

        vector_store.save_local(str(index_path))

        scope_key = self.get_scope_key(
            user_id,
            agent_id
        )

        self.index_cache[scope_key] = vector_store

    # ==========================================
    # REBUILD INDEX FROM SQLITE
    # ==========================================

    def rebuild_index(self, user_id, agent_id):

        self.validate_scope(user_id, agent_id)

        memories = self.memory_store.list_memories(
            user_id=user_id,
            agent_id=agent_id,
            limit=100000
        )

        index_path = self.get_index_path(
            user_id,
            agent_id
        )

        scope_key = self.get_scope_key(
            user_id,
            agent_id
        )

        if not memories:

            if index_path.exists():
                shutil.rmtree(index_path)

            self.index_cache.pop(scope_key, None)

            return None

        documents = [
            self.memory_to_document(memory)
            for memory in memories
        ]

        memory_ids = [
            memory["memory_id"]
            for memory in memories
        ]

        vector_store = FAISS.from_documents(
            documents,
            self.embedding_model,
            ids=memory_ids,
            normalize_L2=True
        )

        self.save_index(
            vector_store,
            user_id,
            agent_id
        )

        return vector_store

    # ==========================================
    # EXACT DUPLICATE DETECTION
    # ==========================================

    def find_exact_duplicate(
        self,
        user_id,
        agent_id,
        content,
        memory_type=None
    ):

        self.validate_scope(user_id, agent_id)

        normalized_content = self.normalize_content(content)

        memories = self.memory_store.list_memories(
            user_id=user_id,
            agent_id=agent_id,
            memory_type=memory_type,
            limit=100000
        )

        for memory in memories:

            existing_content = self.normalize_content(
                memory["content"]
            )

            if existing_content == normalized_content:
                return memory

        return None

    # ==========================================
    # COSINE SIMILARITY FROM NORMALIZED L2
    # ==========================================

    @staticmethod
    def distance_to_similarity(distance):

        # For unit-normalized vectors:
        # squared L2 distance = 2 - 2 * cosine similarity.
        similarity = 1.0 - (float(distance) / 2.0)

        return max(-1.0, min(1.0, similarity))

    # ==========================================
    # SEMANTIC DUPLICATE DETECTION
    # ==========================================

    def find_semantic_duplicate(
        self,
        user_id,
        agent_id,
        content,
        memory_type=None
    ):

        self.validate_scope(user_id, agent_id)
        self.normalize_content(content)

        vector_store = self.load_index(
            user_id,
            agent_id
        )

        if vector_store is None:
            return None

        results = vector_store.similarity_search_with_score(
            content,
            k=self.search_fetch_k
        )

        best_match = None
        best_similarity = -1.0

        for document, distance in results:

            metadata = document.metadata

            # Enforce user and agent isolation.
            if metadata.get("user_id") != user_id:
                continue

            if metadata.get("agent_id") != agent_id:
                continue

            if (
                memory_type is not None
                and metadata.get("memory_type") != memory_type
            ):
                continue

            similarity = self.distance_to_similarity(distance)

            if similarity > best_similarity:
                best_similarity = similarity
                best_match = document

        if best_match is None:
            return None

        if best_similarity < self.similarity_threshold:
            return None

        # Verify that the memory still exists and is active
        # in SQLite before treating it as a duplicate.
        memory = self.memory_store.get_memory(
            memory_id=best_match.metadata["memory_id"],
            user_id=user_id,
            agent_id=agent_id
        )

        if memory is None:
            return None

        return {
            "memory": memory,
            "similarity": best_similarity
        }

    # ==========================================
    # ADD MEMORY
    # ==========================================

    def add_memory(
        self,
        user_id,
        agent_id,
        memory_type,
        content,
        metadata=None,
        expires_at=None
    ):

        self.validate_scope(user_id, agent_id)
        self.normalize_content(content)

        # Step 1: Exact duplicate detection.
        exact_duplicate = self.find_exact_duplicate(
            user_id=user_id,
            agent_id=agent_id,
            content=content,
            memory_type=memory_type
        )

        if exact_duplicate is not None:
            return exact_duplicate["memory_id"]

        # Step 2: Load or recover the persistent index.
        vector_store = self.load_index(
            user_id,
            agent_id
        )

        if vector_store is None:

            vector_store = self.rebuild_index(
                user_id,
                agent_id
            )

        # Step 3: Semantic duplicate detection.
        if vector_store is not None:

            semantic_duplicate = self.find_semantic_duplicate(
                user_id=user_id,
                agent_id=agent_id,
                content=content,
                memory_type=memory_type
            )

            if semantic_duplicate is not None:
                return semantic_duplicate["memory"]["memory_id"]

        # Step 4: Save the memory in SQLite.
        memory_id = self.memory_store.add_memory(
            user_id=user_id,
            agent_id=agent_id,
            memory_type=memory_type,
            content=content,
            metadata=metadata,
            expires_at=expires_at
        )

        # Step 5: Fetch the saved memory.
        memory = self.memory_store.get_memory(
            memory_id=memory_id,
            user_id=user_id,
            agent_id=agent_id
        )

        if memory is None:
            raise RuntimeError(
                "Memory was saved but could not be retrieved."
            )

        document = self.memory_to_document(memory)

        # Step 6: Add the memory to FAISS.
        if vector_store is None:

            vector_store = FAISS.from_documents(
                [document],
                self.embedding_model,
                ids=[memory_id],
                normalize_L2=True
            )

        else:

            vector_store.add_documents(
                [document],
                ids=[memory_id]
            )

        # Step 7: Persist the updated FAISS index.
        self.save_index(
            vector_store,
            user_id,
            agent_id
        )

        return memory_id

    # ==========================================
    # RETRIEVE MEMORIES
    # ==========================================

    def retrieve_memories(
        self,
        query,
        user_id,
        agent_id,
        k=5,
        memory_type=None
    ):

        self.validate_scope(user_id, agent_id)

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if k < 1:
            raise ValueError("k must be positive.")

        vector_store = self.load_index(
            user_id,
            agent_id
        )

        if vector_store is None:

            vector_store = self.rebuild_index(
                user_id,
                agent_id
            )

        if vector_store is None:
            return []

        results = vector_store.similarity_search(
            query,
            k=k,
            filter={
                "user_id": user_id,
                "agent_id": agent_id,
                **(
                    {"memory_type": memory_type}
                    if memory_type is not None
                    else {}
                )
            },
            fetch_k=max(k * 4, self.search_fetch_k)
        )

        active_results = []

        for document in results:

            metadata = document.metadata

            # Verify scope before returning any result.
            if metadata.get("user_id") != user_id:
                continue

            if metadata.get("agent_id") != agent_id:
                continue

            memory = self.memory_store.get_memory(
                memory_id=metadata["memory_id"],
                user_id=user_id,
                agent_id=agent_id
            )

            # SQLite validates active status and expiry.
            if memory is not None:
                active_results.append(document)

        return active_results

    # ==========================================
    # UPDATE MEMORY
    # ==========================================

    def update_memory(
        self,
        memory_id,
        user_id,
        agent_id,
        content=None,
        metadata=None,
        expires_at=None
    ):

        self.validate_scope(user_id, agent_id)

        if content is not None:
            self.normalize_content(content)

        updated = self.memory_store.update_memory(
            memory_id=memory_id,
            user_id=user_id,
            agent_id=agent_id,
            content=content,
            metadata=metadata,
            expires_at=expires_at
        )

        if updated:

            # Rebuild removes the previous vector and indexes
            # the latest active SQLite record.
            self.rebuild_index(
                user_id,
                agent_id
            )

        return updated

    # ==========================================
    # DEACTIVATE MEMORY
    # ==========================================

    def deactivate_memory(
        self,
        memory_id,
        user_id,
        agent_id
    ):

        self.validate_scope(user_id, agent_id)

        deactivated = self.memory_store.deactivate_memory(
            memory_id=memory_id,
            user_id=user_id,
            agent_id=agent_id
        )

        if deactivated:

            self.rebuild_index(
                user_id,
                agent_id
            )

        return deactivated

    # ==========================================
    # MEMORY CONSOLIDATION
    # ==========================================

    def consolidate_memories(
        self,
        user_id,
        agent_id,
        memory_ids,
        consolidated_content=None
    ):

        self.validate_scope(user_id, agent_id)

        if not memory_ids or len(memory_ids) < 2:
            raise ValueError(
                "At least two memory IDs are required."
            )

        if len(set(memory_ids)) != len(memory_ids):
            raise ValueError(
                "Duplicate memory IDs are not allowed."
            )

        memories = []

        for memory_id in memory_ids:

            memory = self.memory_store.get_memory(
                memory_id=memory_id,
                user_id=user_id,
                agent_id=agent_id
            )

            if memory is None:
                raise ValueError(
                    f"Memory not found or inaccessible: {memory_id}"
                )

            memories.append(memory)

        memory_types = {
            memory["memory_type"]
            for memory in memories
        }

        if len(memory_types) != 1:
            raise ValueError(
                "Only memories of the same type can be consolidated."
            )

        original_contents = [
            memory["content"]
            for memory in memories
        ]

        if consolidated_content is not None:

            final_content = consolidated_content

        elif self.consolidation_fn is not None:

            final_content = self.consolidation_fn(
                original_contents
            )

        else:

            # Safe fallback: preserve distinct information.
            unique_contents = []
            seen = set()

            for content in original_contents:

                normalized = self.normalize_content(content)

                if normalized not in seen:
                    seen.add(normalized)
                    unique_contents.append(content.strip())

            final_content = "\n".join(unique_contents)

        self.normalize_content(final_content)

        primary_memory = memories[0]

        updated = self.memory_store.update_memory(
            memory_id=primary_memory["memory_id"],
            user_id=user_id,
            agent_id=agent_id,
            content=final_content
        )

        if not updated:
            raise RuntimeError(
                "Could not update the primary memory."
            )

        for memory in memories[1:]:

            self.memory_store.deactivate_memory(
                memory_id=memory["memory_id"],
                user_id=user_id,
                agent_id=agent_id
            )

        self.rebuild_index(
            user_id,
            agent_id
        )

        return primary_memory["memory_id"]

    # ==========================================
    # EXPIRED MEMORY CLEANUP
    # ==========================================

    def cleanup_expired_memories(
        self,
        user_id=None,
        agent_id=None
    ):

        if (user_id is None) != (agent_id is None):
            raise ValueError(
                "Provide both user_id and agent_id, or neither."
            )

        if user_id is not None:

            self.validate_scope(user_id, agent_id)

            expired_count = self.memory_store.expire_old_memories()

            self.rebuild_index(
                user_id,
                agent_id
            )

            return expired_count

        # SQLite expires all expired records globally.
        expired_count = self.memory_store.expire_old_memories()

        # Rebuild indexes currently loaded in this process.
        # Other persisted indexes are safe because retrieval
        # verifies every result against SQLite.
        loaded_scopes = list(self.index_cache.keys())

        for scope_key in loaded_scopes:

            # Cache is invalidated. The next access rebuilds
            # that scope from active SQLite records.
            self.index_cache.pop(scope_key, None)

        return expired_count

    # ==========================================
    # REFRESH INDEX
    # ==========================================

    def refresh_memory_index(self, user_id, agent_id):

        return self.rebuild_index(
            user_id,
            agent_id
        )
