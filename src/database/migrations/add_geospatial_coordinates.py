"""Add optional latitude/longitude columns to ReliefWeave entity tables.

Run from the project root:
    python -m src.database.migrations.add_geospatial_coordinates

Back up reliefweave.db before running. This migration is idempotent and
preserves existing records; existing coordinates remain NULL until verified.
"""
import sqlite3

from src.database.database import DATABASE_PATH

TARGET_TABLES = ("hospitals", "incidents", "resources", "shelters")


def migrate():
    if not DATABASE_PATH.exists():
        raise SystemExit(
            f"Database not found at {DATABASE_PATH}. Initialize it first."
        )

    connection = sqlite3.connect(str(DATABASE_PATH))
    try:
        cursor = connection.cursor()
        tables = {
            row[0] for row in cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        missing = [name for name in TARGET_TABLES if name not in tables]
        if missing:
            raise RuntimeError(
                "Missing expected tables: " + ", ".join(missing)
            )

        changes = []
        for table in TARGET_TABLES:
            columns = {
                row[1] for row in cursor.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            }
            for column in ("latitude", "longitude"):
                if column not in columns:
                    cursor.execute(
                        f"ALTER TABLE {table} ADD COLUMN {column} REAL"
                    )
                    changes.append(f"{table}.{column}")

        connection.commit()
        if changes:
            print("Geospatial migration completed:")
            for item in changes:
                print(f"  + {item}")
        else:
            print("Geospatial migration skipped: all columns already exist.")
        print("Existing records preserved; coordinate values are NULL.")
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    migrate()
