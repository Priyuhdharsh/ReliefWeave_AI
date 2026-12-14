
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker


# 1. Get project root directory
BASE_DIR = Path(__file__).resolve().parents[2]

# 2. Define SQLite database file path
DATABASE_PATH = BASE_DIR / "reliefweave.db"

# 3. Create database URL
DATABASE_URL = URL.create(
    drivername="sqlite",
    database=str(DATABASE_PATH)
)

# 4. Create SQLAlchemy engine
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

# 5. Create Session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# 6. Create Base class for ORM models
class Base(DeclarativeBase):
    pass


# 7. Database dependency for FastAPI
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
