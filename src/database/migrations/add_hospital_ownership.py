"""Add users.hospital_id to an existing SQLite ReliefWeave database.

Run once after backing up reliefweave.db:
    python -m src.database.migrations.add_hospital_ownership
"""
import sqlite3

from src.database.database import DATABASE_PATH


def migrate():
    if not DATABASE_PATH.exists():
        raise SystemExit(
            f"Database not found at {DATABASE_PATH}. "
            "Initialize the database first."
        )

    connection = sqlite3.connect(str(DATABASE_PATH))
    try:
        cursor = connection.cursor()

        tables = {
            row[0]
            for row in cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if "users" not in tables or "hospitals" not in tables:
            raise RuntimeError(
                "Expected users and hospitals tables. "
                "Run the existing database initialization first."
            )

        columns = {
            row[1]
            for row in cursor.execute("PRAGMA table_info(users)").fetchall()
        }

        if "hospital_id" not in columns:
            cursor.execute(
                "ALTER TABLE users ADD COLUMN hospital_id INTEGER "
                "REFERENCES hospitals(hospital_id) ON DELETE SET NULL"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS ix_users_hospital_id "
                "ON users(hospital_id)"
            )
            connection.commit()
            print("Migration completed: users.hospital_id added.")
        else:
            print("Migration skipped: users.hospital_id already exists.")

        unlinked = cursor.execute(
            "SELECT username FROM users "
            "WHERE role = 'Hospital' AND hospital_id IS NULL"
        ).fetchall()

        if unlinked:
            print("\nExisting Hospital users still need hospital assignment:")
            for (username,) in unlinked:
                print(f"  - {username}")
            print(
                "\nCreate replacement Hospital accounts with --hospital-id, "
                "or assign these existing accounts after confirming their "
                "correct hospital. They cannot log in until linked."
            )
        else:
            print("No unlinked Hospital users found.")
    finally:
        connection.close()


if __name__ == "__main__":
    migrate()
