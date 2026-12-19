
from sqlalchemy.orm import Session

from src.database.repository import (
    get_all_incidents,
    get_all_hospitals,
    get_all_resources,
    get_all_shelters,
)
from src.schemas.agent_map_schema import (
    AgentMapEntity,
    AgentMapResponse,
)


def _priority(value: str | None) -> str:
    normalized = (value or "").strip().lower()

    if normalized in {"critical", "high", "medium", "low"}:
        return normalized

    return "low"


def _coordinates(record):
    latitude = record.latitude
    longitude = record.longitude

    if latitude is None or longitude is None:
        return None, None

    return latitude, longitude


def collect_agent_map_entities(
    db: Session,
    goal: str,
    summary: str,
    evidence_status: str,
) -> AgentMapResponse:
    """Build map entities exclusively from database records."""

    entities = []

    # Incidents
    for item in get_all_incidents(db):
        latitude, longitude = _coordinates(item)

        entities.append(
            AgentMapEntity(
                entity_type="incident",
                entity_id=item.incident_id,
                name=item.title,
                latitude=latitude,
                longitude=longitude,
                status=item.status,
                priority=_priority(item.severity),
                evidence_source=f"database:incidents:{item.incident_id}",
            )
        )

    # Hospitals
    for item in get_all_hospitals(db):
        latitude, longitude = _coordinates(item)

        entities.append(
            AgentMapEntity(
                entity_type="hospital",
                entity_id=item.hospital_id,
                name=item.hospital_name,
                latitude=latitude,
                longitude=longitude,
                status=item.status,
                priority="low",
                evidence_source=f"database:hospitals:{item.hospital_id}",
            )
        )

    # Shelters
    for item in get_all_shelters(db):
        latitude, longitude = _coordinates(item)

        entities.append(
            AgentMapEntity(
                entity_type="shelter",
                entity_id=item.shelter_id,
                name=item.shelter_name,
                latitude=latitude,
                longitude=longitude,
                status=item.status,
                priority="low",
                evidence_source=f"database:shelters:{item.shelter_id}",
            )
        )

    # Resources
    for item in get_all_resources(db):
        latitude, longitude = _coordinates(item)

        entities.append(
            AgentMapEntity(
                entity_type="resource",
                entity_id=item.resource_id,
                name=item.resource_name,
                latitude=latitude,
                longitude=longitude,
                status=item.status,
                priority="low",
                evidence_source=f"database:resources:{item.resource_id}",
            )
        )

    return AgentMapResponse(
        goal=goal,
        summary=summary,
        evidence_status=evidence_status,
        map_entities=entities,
    )
