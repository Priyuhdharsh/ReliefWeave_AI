"""Idempotently add synthetic Chennai demo records to ReliefWeave AI.

Run from project root: python -m scripts.seed_demo_data
Existing records are never updated or deleted. A timestamped DB backup is made first.
"""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from src.database.database import DATABASE_PATH, SessionLocal
from src.database.models import Hospital, Incident, Resource, Shelter

DEMO_PREFIX = "[DEMO]"

HOSPITALS = [
    {"hospital_name": f"{DEMO_PREFIX} Stanley Medical College Hospital", "total_beds": 180, "available_beds": 72, "status": "AVAILABLE", "latitude": 13.1075, "longitude": 80.2870},
    {"hospital_name": f"{DEMO_PREFIX} Government Peripheral Hospital Tondiarpet", "total_beds": 120, "available_beds": 48, "status": "AVAILABLE", "latitude": 13.1290, "longitude": 80.2900},
    {"hospital_name": f"{DEMO_PREFIX} Government RSRM Hospital Royapuram", "total_beds": 140, "available_beds": 55, "status": "AVAILABLE", "latitude": 13.1130, "longitude": 80.2950},
    {"hospital_name": f"{DEMO_PREFIX} Demo Emergency Care Centre Washermanpet", "total_beds": 60, "available_beds": 24, "status": "AVAILABLE", "latitude": 13.1080, "longitude": 80.2800},
]

INCIDENTS = [
    {"title": f"{DEMO_PREFIX} Road blockage - Washermanpet", "description": "Synthetic exercise scenario: a waterlogged arterial road is partially blocked. Verify the route and coordinate safe diversion before dispatch.", "location": "Washermanpet, Chennai", "severity": "HIGH", "affected_people": 85, "status": "VERIFIED", "latitude": 13.1080, "longitude": 80.2800},
    {"title": f"{DEMO_PREFIX} Waterlogging - Tondiarpet", "description": "Synthetic exercise scenario: street-level waterlogging affects residential access. Assess safe access and prioritize vulnerable residents.", "location": "Tondiarpet, Chennai", "severity": "HIGH", "affected_people": 120, "status": "IN_PROGRESS", "latitude": 13.1270, "longitude": 80.2900},
    {"title": f"{DEMO_PREFIX} Flood alert - Royapuram", "description": "Synthetic exercise scenario: rising water is reported near low-lying streets. Confirm observations and coordinate public safety messaging.", "location": "Royapuram, Chennai", "severity": "CRITICAL", "affected_people": 210, "status": "VERIFIED", "latitude": 13.1135, "longitude": 80.2950},
    {"title": f"{DEMO_PREFIX} Medical assistance - Old Washermanpet", "description": "Synthetic exercise scenario: multiple residents request medical assessment. Coordinate triage and ambulance access using verified routes.", "location": "Old Washermanpet, Chennai", "severity": "MEDIUM", "affected_people": 32, "status": "REPORTED", "latitude": 13.1120, "longitude": 80.2820},
    {"title": f"{DEMO_PREFIX} Shelter demand - Korukkupet", "description": "Synthetic exercise scenario: temporary shelter capacity is requested for displaced households. Check available occupancy before referral.", "location": "Korukkupet, Chennai", "severity": "HIGH", "affected_people": 95, "status": "IN_PROGRESS", "latitude": 13.1180, "longitude": 80.2860},
]

SHELTERS = [
    {"shelter_name": f"{DEMO_PREFIX} Washermanpet Community Relief Centre", "location": "Washermanpet, Chennai", "capacity": 180, "occupied_count": 64, "status": "OPEN", "latitude": 13.1090, "longitude": 80.2810},
    {"shelter_name": f"{DEMO_PREFIX} Tondiarpet Relief School", "location": "Tondiarpet, Chennai", "capacity": 220, "occupied_count": 130, "status": "OPEN", "latitude": 13.1280, "longitude": 80.2910},
    {"shelter_name": f"{DEMO_PREFIX} Royapuram Community Hall", "location": "Royapuram, Chennai", "capacity": 160, "occupied_count": 72, "status": "OPEN", "latitude": 13.1140, "longitude": 80.2960},
    {"shelter_name": f"{DEMO_PREFIX} Korukkupet Temporary Shelter", "location": "Korukkupet, Chennai", "capacity": 140, "occupied_count": 45, "status": "OPEN", "latitude": 13.1190, "longitude": 80.2870},
]

RESOURCES = [
    {"resource_name": f"{DEMO_PREFIX} Ambulance Unit A", "category": "AMBULANCE", "quantity": 4, "available_quantity": 3, "location": "Washermanpet, Chennai", "status": "AVAILABLE", "latitude": 13.1080, "longitude": 80.2800},
    {"resource_name": f"{DEMO_PREFIX} Ambulance Unit B", "category": "AMBULANCE", "quantity": 3, "available_quantity": 2, "location": "Tondiarpet, Chennai", "status": "AVAILABLE", "latitude": 13.1270, "longitude": 80.2900},
    {"resource_name": f"{DEMO_PREFIX} Rescue Boat Team 1", "category": "RESCUE_BOAT", "quantity": 5, "available_quantity": 3, "location": "Royapuram, Chennai", "status": "AVAILABLE", "latitude": 13.1135, "longitude": 80.2950},
    {"resource_name": f"{DEMO_PREFIX} Food Kit Stock", "category": "FOOD_KIT", "quantity": 500, "available_quantity": 380, "location": "Tondiarpet, Chennai", "status": "AVAILABLE", "latitude": 13.1270, "longitude": 80.2900},
    {"resource_name": f"{DEMO_PREFIX} Drinking Water Crates", "category": "DRINKING_WATER", "quantity": 300, "available_quantity": 240, "location": "Washermanpet, Chennai", "status": "AVAILABLE", "latitude": 13.1080, "longitude": 80.2800},
    {"resource_name": f"{DEMO_PREFIX} Mobile Medical Team", "category": "MEDICAL_TEAM", "quantity": 6, "available_quantity": 4, "location": "Royapuram, Chennai", "status": "AVAILABLE", "latitude": 13.1130, "longitude": 80.2950},
    {"resource_name": f"{DEMO_PREFIX} Rescue Volunteer Group", "category": "VOLUNTEER", "quantity": 40, "available_quantity": 28, "location": "Korukkupet, Chennai", "status": "AVAILABLE", "latitude": 13.1180, "longitude": 80.2860},
    {"resource_name": f"{DEMO_PREFIX} First Aid Kit Stock", "category": "MEDICAL_SUPPLY", "quantity": 150, "available_quantity": 112, "location": "Old Washermanpet, Chennai", "status": "AVAILABLE", "latitude": 13.1120, "longitude": 80.2820},
]


def _insert_missing(db, model, key: str, records: list[dict]) -> int:
    added = 0
    existing = set(db.scalars(select(getattr(model, key))).all())
    for record in records:
        value = record[key]
        if value in existing:
            continue
        db.add(model(**record))
        existing.add(value)
        added += 1
    db.flush()
    return added


def main() -> None:
    db_path = Path(DATABASE_PATH)
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found: {db_path}. Start from the project root and initialize the DB first.")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = db_path.with_name(f"{db_path.stem}.before_demo_seed_{stamp}{db_path.suffix}")
    shutil.copy2(db_path, backup)
    print(f"Database backup: {backup}")

    counts = {}
    with SessionLocal() as db:
        try:
            counts["hospitals_added"] = _insert_missing(db, Hospital, "hospital_name", HOSPITALS)
            counts["incidents_added"] = _insert_missing(db, Incident, "title", INCIDENTS)
            counts["shelters_added"] = _insert_missing(db, Shelter, "shelter_name", SHELTERS)
            counts["resources_added"] = _insert_missing(db, Resource, "resource_name", RESOURCES)
            db.commit()
        except Exception:
            db.rollback()
            raise

        for label, model in (("hospitals_total", Hospital), ("incidents_total", Incident), ("shelters_total", Shelter), ("resources_total", Resource)):
            counts[label] = db.query(model).count()

    print("Synthetic demo seed completed (existing records preserved).")
    for key, value in counts.items():
        print(f"{key}: {value}")
    print("NOTE: coordinates and operational figures are illustrative demo data, not live emergency information.")


if __name__ == "__main__":
    main()
