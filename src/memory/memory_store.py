
import sqlite3
import json
import uuid

from pathlib import Path
from datetime import datetime, timezone


class MemoryStore:

    # ==========================================
    # INITIALIZATION
    # ==========================================

    def __init__(self, db_path="data/memory/agent_memory.db"):

        self.db_path = Path(db_path)

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.initialize_database()

    # ==========================================
    # DATABASE CONNECTION
    # ==========================================

    def get_connection(self):

        connection = sqlite3.connect(self.db_path)

        connection.row_factory = sqlite3.Row

        return connection

    # ==========================================
    # CURRENT UTC TIMESTAMP
    # ==========================================

    @staticmethod
    def get_current_timestamp():

        return datetime.now(timezone.utc).isoformat()

    # ==========================================
    # INITIALIZE DATABASE
    # ==========================================

    def initialize_database(self):

        with self.get_connection() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS agent_memories (

                    memory_id TEXT PRIMARY KEY,

                    user_id TEXT NOT NULL,

                    agent_id TEXT NOT NULL,

                    memory_type TEXT NOT NULL,

                    content TEXT NOT NULL,

                    metadata TEXT,

                    created_at TEXT NOT NULL,

                    updated_at TEXT NOT NULL,

                    expires_at TEXT,

                    is_active INTEGER DEFAULT 1
                )
            """)

            # Migration for databases created using
            # the earlier version of this table.
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(agent_memories)"
                ).fetchall()
            }

            if "is_active" not in columns:

                connection.execute("""
                    ALTER TABLE agent_memories
                    ADD COLUMN is_active INTEGER DEFAULT 1
                """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_agent_memories_user_agent
                ON agent_memories(user_id, agent_id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_agent_memories_type
                ON agent_memories(memory_type)
            """)

            connection.commit()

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

        if not user_id or not user_id.strip():
            raise ValueError("user_id cannot be empty.")

        if not agent_id or not agent_id.strip():
            raise ValueError("agent_id cannot be empty.")

        if not memory_type or not memory_type.strip():
            raise ValueError("memory_type cannot be empty.")

        if not content or not content.strip():
            raise ValueError("Memory content cannot be empty.")

        memory_id = str(uuid.uuid4())

        current_time = self.get_current_timestamp()

        metadata_json = json.dumps(
            metadata or {},
            ensure_ascii=False
        )

        query = """
            INSERT INTO agent_memories (
                memory_id,
                user_id,
                agent_id,
                memory_type,
                content,
                metadata,
                created_at,
                updated_at,
                expires_at,
                is_active
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """

        with self.get_connection() as connection:

            connection.execute(
                query,
                (
                    memory_id,
                    user_id,
                    agent_id,
                    memory_type,
                    content,
                    metadata_json,
                    current_time,
                    current_time,
                    expires_at
                )
            )

            connection.commit()

        return memory_id

    # ==========================================
    # CONVERT DATABASE ROW
    # ==========================================

    @staticmethod
    def format_memory(row):

        if row is None:
            return None

        memory = dict(row)

        memory["metadata"] = json.loads(
            memory["metadata"] or "{}"
        )

        return memory

    # ==========================================
    # GET MEMORY BY ID
    # ==========================================

    def get_memory(
        self,
        memory_id,
        user_id,
        agent_id
    ):

        query = """
            SELECT *
            FROM agent_memories
            WHERE memory_id = ?
              AND user_id = ?
              AND agent_id = ?
              AND is_active = 1
              AND (
                  expires_at IS NULL
                  OR expires_at > ?
              )
        """

        with self.get_connection() as connection:

            row = connection.execute(
                query,
                (
                    memory_id,
                    user_id,
                    agent_id,
                    self.get_current_timestamp()
                )
            ).fetchone()

        return self.format_memory(row)

    # ==========================================
    # LIST MEMORIES
    # ==========================================

    def list_memories(
        self,
        user_id,
        agent_id,
        memory_type=None,
        limit=50
    ):

        if limit < 1:
            raise ValueError("limit must be positive.")

        query = """
            SELECT *
            FROM agent_memories
            WHERE user_id = ?
              AND agent_id = ?
              AND is_active = 1
              AND (
                  expires_at IS NULL
                  OR expires_at > ?
              )
        """

        params = [
            user_id,
            agent_id,
            self.get_current_timestamp()
        ]

        if memory_type:

            query += " AND memory_type = ?"

            params.append(memory_type)

        query += """
            ORDER BY updated_at DESC
            LIMIT ?
        """

        params.append(limit)

        with self.get_connection() as connection:

            rows = connection.execute(
                query,
                params
            ).fetchall()

        return [
            self.format_memory(row)
            for row in rows
        ]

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

        updates = []
        params = []

        if content is not None:

            if not content.strip():
                raise ValueError("Content cannot be empty.")

            updates.append("content = ?")
            params.append(content)

        if metadata is not None:

            updates.append("metadata = ?")

            params.append(
                json.dumps(
                    metadata,
                    ensure_ascii=False
                )
            )

        if expires_at is not None:

            updates.append("expires_at = ?")
            params.append(expires_at)

        if not updates:
            raise ValueError("No fields provided for update.")

        updates.append("updated_at = ?")

        params.append(
            self.get_current_timestamp()
        )

        params.extend([
            memory_id,
            user_id,
            agent_id
        ])

        query = f"""
            UPDATE agent_memories
            SET {", ".join(updates)}
            WHERE memory_id = ?
              AND user_id = ?
              AND agent_id = ?
              AND is_active = 1
        """

        with self.get_connection() as connection:

            cursor = connection.execute(
                query,
                params
            )

            connection.commit()

        return cursor.rowcount > 0

    # ==========================================
    # DEACTIVATE MEMORY
    # ==========================================

    def deactivate_memory(
        self,
        memory_id,
        user_id,
        agent_id
    ):

        query = """
            UPDATE agent_memories
            SET is_active = 0,
                updated_at = ?
            WHERE memory_id = ?
              AND user_id = ?
              AND agent_id = ?
              AND is_active = 1
        """

        with self.get_connection() as connection:

            cursor = connection.execute(
                query,
                (
                    self.get_current_timestamp(),
                    memory_id,
                    user_id,
                    agent_id
                )
            )

            connection.commit()

        return cursor.rowcount > 0

    # ==========================================
    # EXPIRE OLD MEMORIES
    # ==========================================

    def expire_old_memories(self):

        current_time = self.get_current_timestamp()

        query = """
            UPDATE agent_memories
            SET is_active = 0,
                updated_at = ?
            WHERE expires_at IS NOT NULL
              AND expires_at <= ?
              AND is_active = 1
        """

        with self.get_connection() as connection:

            cursor = connection.execute(
                query,
                (
                    current_time,
                    current_time
                )
            )

            connection.commit()

        return cursor.rowcount
