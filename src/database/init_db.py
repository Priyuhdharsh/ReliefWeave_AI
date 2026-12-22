from src.database.database import Base, engine

# Import all models so SQLAlchemy registers their tables and relationships.
from src.database.models import Attachment, AuditLog, EvidenceChunk, Hospital, Incident, Resource, Shelter  # noqa: F401
from src.auth.models import User  # noqa: F401


def create_tables():
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully!")
    print("Registered tables:", list(Base.metadata.tables.keys()))
    print("Database location:", engine.url.database)


if __name__ == "__main__":
    create_tables()
