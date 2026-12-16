
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database.database import Base
from src.database import repository


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSession = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)

db = TestingSession()

try:
    # HOSPITAL CRUD
    hospital = repository.create_hospital(
        db, "Test Hospital", 100, 80
    )
    assert repository.get_hospital(db, hospital.hospital_id)
    assert len(repository.get_all_hospitals(db)) == 1

    repository.update_hospital(
        db, hospital.hospital_id, {"available_beds": 70}
    )
    assert repository.get_hospital(
        db, hospital.hospital_id
    ).available_beds == 70

    assert repository.delete_hospital(db, hospital.hospital_id)

    # INCIDENT CRUD
    incident = repository.create_incident(db, {
        "title": "Flood",
        "description": "Heavy rainfall",
        "location": "Chennai",
        "severity": "HIGH",
        "affected_people": 100,
        "status": "REPORTED",
    })
    assert repository.get_incident(db, incident.incident_id)
    assert len(repository.get_all_incidents(db)) == 1
    repository.update_incident(
        db, incident.incident_id, {"status": "VERIFIED"}
    )
    assert repository.delete_incident(db, incident.incident_id)

    # RESOURCE CRUD
    resource = repository.create_resource(db, {
        "resource_name": "Food Kits",
        "category": "FOOD",
        "quantity": 100,
        "available_quantity": 80,
        "location": "Chennai",
        "status": "AVAILABLE",
    })
    assert repository.get_resource(db, resource.resource_id)
    assert len(repository.get_all_resources(db)) == 1
    repository.update_resource(
        db, resource.resource_id, {"available_quantity": 60}
    )
    assert repository.delete_resource(db, resource.resource_id)

    # SHELTER CRUD
    shelter = repository.create_shelter(db, {
        "shelter_name": "Relief Centre",
        "location": "Chennai",
        "capacity": 200,
        "occupied_count": 50,
        "status": "OPEN",
    })
    assert repository.get_shelter(db, shelter.shelter_id)
    assert len(repository.get_all_shelters(db)) == 1
    repository.update_shelter(
        db, shelter.shelter_id, {"occupied_count": 70}
    )
    assert repository.delete_shelter(db, shelter.shelter_id)

    print("Hospital CRUD: PASSED")
    print("Incident CRUD: PASSED")
    print("Resource CRUD: PASSED")
    print("Shelter CRUD: PASSED")
    print("ALL REPOSITORY TESTS PASSED")

finally:
    db.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
