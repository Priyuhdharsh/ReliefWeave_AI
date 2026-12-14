
import sqlite3
from pathlib import Path

# Locate database file
BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_PATH = BASE_DIR / "reliefweave.db"

# Connect to SQLite
conn = sqlite3.connect(DATABASE_PATH)
cursor = conn.cursor()

# Verify tables
cursor.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
)
tables = cursor.fetchall()

print("Tables:", tables)

# Verify hospital columns
cursor.execute("PRAGMA table_info(hospitals)")
columns = cursor.fetchall()

print("\nHospital Columns:")

for column in columns:
    print(column)

conn.close()
