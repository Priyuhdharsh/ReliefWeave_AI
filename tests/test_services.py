from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database.database import Base
from src.services import hospital_service, incident_service, resource_service, shelter_service


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)
db = TestingSession()

try:
    # HOSPITAL: create, read/list, update, summary, delete
    hospital = hospital_service.register_hospital(db, "Test Hospital", 100, 80)
    assert hospital_service.get_hospital_details(db, hospital.hospital_id) is not None
    assert len(hospital_service.list_hospitals(db)) == 1
    hospital_service.update_hospital_capacity(db, hospital.hospital_id, 70)
    assert hospital_service.get_hospital_details(db, hospital.hospital_id).available_beds == 70
    assert hospital_service.get_hospital_summary(db)["occupied_beds"] == 30
    try:
        hospital_service.register_hospital(db, "Invalid Hospital", 10, 11)
        raise AssertionError("Hospital capacity validation did not reject invalid data")
    except ValueError:
        pass
    assert hospital_service.delete_hospital(db, hospital.hospital_id)
    print("Hospital service: PASSED")

    # INCIDENT: create, read/list, update, validation, delete
    incident = incident_service.create_incident(db, {
        "title": "Flood", "description": "Heavy rainfall", "location": "Chennai",
        "severity": "high", "affected_people": 100, "status": "reported",
    })
    assert incident_service.get_incident_details(db, incident.incident_id) is not None
    assert len(incident_service.list_incidents(db)) == 1
    incident_service.update_incident(db, incident.incident_id, {"status": "verified"})
    assert incident_service.get_incident_details(db, incident.incident_id).status == "VERIFIED"
    try:
        incident_service.create_incident(db, {
            "title": "Invalid", "description": "Invalid severity", "location": "Chennai",
            "severity": "EXTREME", "affected_people": 1, "status": "REPORTED",
        })
        raise AssertionError("Incident severity validation did not reject invalid data")
    except ValueError:
        pass
    assert incident_service.delete_incident(db, incident.incident_id)
    print("Incident service: PASSED")

    # RESOURCE: create, read/list, update, validation, delete
    resource = resource_service.create_resource(db, {
        "resource_name": "Food Kits", "category": "FOOD", "quantity": 100,
        "available_quantity": 80, "location": "Chennai", "status": "available",
    })
    assert resource_service.get_resource_details(db, resource.resource_id) is not None
    assert len(resource_service.list_resources(db)) == 1
    resource_service.update_resource(db, resource.resource_id, {"available_quantity": 60})
    assert resource_service.get_resource_details(db, resource.resource_id).available_quantity == 60
    try:
        resource_service.create_resource(db, {
            "resource_name": "Invalid Kits", "category": "FOOD", "quantity": 10,
            "available_quantity": 11, "location": "Chennai", "status": "AVAILABLE",
        })
        raise AssertionError("Resource quantity validation did not reject invalid data")
    except ValueError:
        pass
    assert resource_service.delete_resource(db, resource.resource_id)
    print("Resource service: PASSED")

    # SHELTER: create, read/list, update, validation, delete
    shelter = shelter_service.create_shelter(db, {
        "shelter_name": "Relief Centre", "location": "Chennai", "capacity": 200,
        "occupied_count": 50, "status": "open",
    })
    assert shelter_service.get_shelter_details(db, shelter.shelter_id) is not None
    assert len(shelter_service.list_shelters(db)) == 1
    shelter_service.update_shelter(db, shelter.shelter_id, {"occupied_count": 70})
    assert shelter_service.get_shelter_details(db, shelter.shelter_id).occupied_count == 70
    try:
        shelter_service.create_shelter(db, {
            "shelter_name": "Invalid Centre", "location": "Chennai", "capacity": 10,
            "occupied_count": 11, "status": "OPEN",
        })
        raise AssertionError("Shelter capacity validation did not reject invalid data")
    except ValueError:
        pass
    assert shelter_service.delete_shelter(db, shelter.shelter_id)
    print("Shelter service: PASSED")

    print("ALL SERVICE TESTS PASSED")
finally:
    db.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
