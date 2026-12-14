from src.database.database import Base, engine
from src.database.models import Hospital

print("Registered tables:", Base.metadata.tables.keys())
print("Database location:", engine.url.database)

def create_tables():
    Base.metadata.create_all(bind=engine)

    print("Tables created successfully!")
    print("Tables:", Base.metadata.tables.keys())

if __name__ == "__main__":
    create_tables()