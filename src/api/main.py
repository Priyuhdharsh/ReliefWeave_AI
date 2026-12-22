
from contextlib import asynccontextmanager
from functools import lru_cache
import logging
import os
import threading

from fastapi import FastAPI, Depends, HTTPException, Request

from src.api.auth_router import router as auth_router
from src.api.attachments_router import router as attachments_router
from src.api.evaluation_router import router as evaluation_router
from src.api.knowledge_graph_router import router as knowledge_graph_router
from src.api.evidence_search_router import router as evidence_search_router
from src.api.system_router import router as system_router
from src.auth.permissions import require_permission, get_current_user
from src.auth.models import User
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.database.database import get_db

from src.schemas.hospital import (
    HospitalCreateRequest,
    HospitalCapacityUpdateRequest,
    HospitalUpdateRequest,
)
from src.schemas.incident import (
    IncidentCreateRequest,
    IncidentUpdateRequest,
)
from src.schemas.resource import (
    ResourceCreateRequest,
    ResourceUpdateRequest,
)
from src.schemas.shelter import (
    ShelterCreateRequest,
    ShelterUpdateRequest,
)

from src.services import (
    hospital_service,
    incident_service,
    resource_service,
    shelter_service,
)


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Create any table that is missing (for example evidence_chunks and audit_logs
    # after an upgrade). Existing tables and data are left untouched.
    try:
        from src.database.database import Base, engine
        from src.database import init_db  # noqa: F401 - registers every model

        Base.metadata.create_all(bind=engine)
    except Exception:
        logger.exception("Could not create missing database tables")

    # Load the RAG resources (documents, FAISS, BM25, reranker) in the background, so the
    # first query does not pay for it and time out. Set RELIEFWEAVE_WARMUP=0 to disable.
    if os.getenv("RELIEFWEAVE_WARMUP", "1") != "0":
        def _warm_up():
            try:
                get_rag_resources()
                logger.info("RAG resources are ready.")
            except Exception:
                logger.exception("RAG warm-up failed; the first query will retry loading.")

        threading.Thread(target=_warm_up, name="rag-warmup", daemon=True).start()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="ReliefWeave AI",
    description="Emergency Response and Resource Coordination Platform",
    version="0.2.0",
)


app.include_router(auth_router)
app.include_router(attachments_router)
app.include_router(evaluation_router)
app.include_router(knowledge_graph_router)
app.include_router(evidence_search_router)
app.include_router(system_router)


@app.middleware("http")
async def audit_writes(request: Request, call_next):
    """Record who changed what. Reads are not logged; failures never affect the response."""
    response = await call_next(request)
    try:
        path = request.url.path
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and path not in {"/emergency/review", "/auth/login"}:
            from src.auth.security import decode_access_token
            from src.services import audit_service

            username = role = None
            header = request.headers.get("authorization", "")
            if header.lower().startswith("bearer "):
                try:
                    payload = decode_access_token(header[7:])
                    username, role = payload.get("sub"), payload.get("role")
                except Exception:
                    pass
            action = "request"
            get_session = app.dependency_overrides.get(get_db, get_db)
            generator = get_session()
            db = next(generator)
            try:
                audit_service.record(db, action, username, role, request.method, path, response.status_code)
            finally:
                generator.close()
    except Exception:
        logger.exception("Audit logging failed")
    return response


class EmergencyRequest(BaseModel):
    goal: str = Field(min_length=10, max_length=2000)
    # Evidence (images, short videos, documents) uploaded through /attachments.
    attachment_ids: list[int] = Field(default_factory=list, max_length=5)


# =====================================================
# SHARED HELPERS
# =====================================================

def handle_validation_error(error: ValueError):
    raise HTTPException(status_code=400, detail=str(error))


def ensure_record_exists(record, entity_name: str):
    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"{entity_name} not found",
        )
    return record


def ensure_hospital_scope(user: User, hospital_id: int):
    """Limit Hospital-role users to the hospital assigned to their account."""
    if user.role == "Hospital":
        if user.hospital_id is None:
            raise HTTPException(
                status_code=403,
                detail="Hospital account is not linked to a hospital",
            )
        if user.hospital_id != hospital_id:
            # Return 404 so the API does not disclose another hospital's existence.
            raise HTTPException(status_code=404, detail="Hospital not found")


def ensure_deleted(result, entity_name: str):
    if not result:
        raise HTTPException(
            status_code=404,
            detail=f"{entity_name} not found",
        )
    return {
        "message": f"{entity_name} deleted successfully"
    }


def hospital_response(hospital):
    return {
        "hospital_id": hospital.hospital_id,
        "hospital_name": hospital.hospital_name,
        "total_beds": hospital.total_beds,
        "available_beds": hospital.available_beds,
        "status": hospital.status,
        "latitude": hospital.latitude,
        "longitude": hospital.longitude,
    }


def incident_response(incident):
    return {
        "incident_id": incident.incident_id,
        "title": incident.title,
        "description": incident.description,
        "location": incident.location,
        "latitude": incident.latitude,
        "longitude": incident.longitude,
        "severity": incident.severity,
        "affected_people": incident.affected_people,
        "status": incident.status,
        "created_at": incident.created_at,
    }


def resource_response(resource):
    return {
        "resource_id": resource.resource_id,
        "resource_name": resource.resource_name,
        "category": resource.category,
        "quantity": resource.quantity,
        "available_quantity": resource.available_quantity,
        "location": resource.location,
        "latitude": resource.latitude,
        "longitude": resource.longitude,
        "status": resource.status,
        "created_at": resource.created_at,
    }


def shelter_response(shelter):
    return {
        "shelter_id": shelter.shelter_id,
        "shelter_name": shelter.shelter_name,
        "location": shelter.location,
        "latitude": shelter.latitude,
        "longitude": shelter.longitude,
        "capacity": shelter.capacity,
        "occupied_count": shelter.occupied_count,
        "status": shelter.status,
        "created_at": shelter.created_at,
    }


# =====================================================
# RAG RESOURCE INITIALIZATION
# =====================================================

@lru_cache(maxsize=1)
def get_rag_resources():
    from src.workflows.agentic_rag import initialize_resources
    return initialize_resources()


# =====================================================
# HEALTH CHECK
# =====================================================

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "ReliefWeave AI",
    }


# =====================================================
# HOSPITAL MANAGEMENT
# =====================================================

@app.post("/hospital", status_code=201, dependencies=[Depends(require_permission("hospitals:create"))])
def create_hospital_endpoint(
    request: HospitalCreateRequest,
    db: Session = Depends(get_db),
):
    try:
        hospital = hospital_service.register_hospital(
            db,
            request.hospital_name,
            request.total_beds,
            request.available_beds,
            request.latitude,
            request.longitude,
        )
    except ValueError as error:
        handle_validation_error(error)

    return {
        "message": "Hospital created successfully",
        **hospital_response(hospital),
    }


@app.get("/hospitals", dependencies=[Depends(require_permission("hospitals:read"))])
def list_hospitals_endpoint(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role == "Hospital":
        if user.hospital_id is None:
            raise HTTPException(status_code=403, detail="Hospital account is not linked to a hospital")
        hospital = hospital_service.get_hospital_details(db, user.hospital_id)
        ensure_record_exists(hospital, "Hospital")
        return [hospital_response(hospital)]

    hospitals = hospital_service.list_hospitals(db)
    return [hospital_response(item) for item in hospitals]


@app.get("/hospital/{hospital_id}", dependencies=[Depends(require_permission("hospitals:read"))])
def get_hospital_endpoint(
    hospital_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    hospital = hospital_service.get_hospital_details(db, hospital_id)
    ensure_record_exists(hospital, "Hospital")
    ensure_hospital_scope(user, hospital_id)
    return hospital_response(hospital)


@app.patch("/hospital/capacity", dependencies=[Depends(require_permission("hospitals:write"))])
def update_hospital_capacity_endpoint(
    request: HospitalCapacityUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ensure_hospital_scope(user, request.hospital_id)
    try:
        hospital = hospital_service.update_hospital_capacity(
            db,
            request.hospital_id,
            request.available_beds,
        )
    except ValueError as error:
        handle_validation_error(error)

    ensure_record_exists(hospital, "Hospital")

    return {
        "message": "Hospital capacity updated successfully",
        **hospital_response(hospital),
    }


@app.patch("/hospital/{hospital_id}", dependencies=[Depends(require_permission("hospitals:write"))])
def update_hospital_endpoint(
    hospital_id: int,
    request: HospitalUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ensure_hospital_scope(user, hospital_id)
    data = request.model_dump(exclude_unset=True)

    if not data:
        raise HTTPException(
            status_code=400,
            detail="At least one field must be provided",
        )

    try:
        hospital = hospital_service.update_hospital(
            db, hospital_id, data
        )
    except ValueError as error:
        handle_validation_error(error)

    ensure_record_exists(hospital, "Hospital")
    return {
        "message": "Hospital updated successfully",
        **hospital_response(hospital),
    }


@app.delete("/hospital/{hospital_id}", dependencies=[Depends(require_permission("hospitals:delete"))])
def delete_hospital_endpoint(
    hospital_id: int,
    db: Session = Depends(get_db),
):
    result = hospital_service.delete_hospital(db, hospital_id)
    return ensure_deleted(result, "Hospital")


@app.get("/hospitals/summary", dependencies=[Depends(require_permission("hospitals:read"))])
def hospital_summary_endpoint(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role == "Hospital":
        if user.hospital_id is None:
            raise HTTPException(status_code=403, detail="Hospital account is not linked to a hospital")
        hospital = hospital_service.get_hospital_details(db, user.hospital_id)
        ensure_record_exists(hospital, "Hospital")
        return {
            "total_hospitals": 1,
            "total_beds": hospital.total_beds,
            "available_beds": hospital.available_beds,
            "occupied_beds": hospital.total_beds - hospital.available_beds,
        }
    return hospital_service.get_hospital_summary(db)


# =====================================================
# INCIDENT MANAGEMENT
# =====================================================

@app.post("/incidents", status_code=201, dependencies=[Depends(require_permission("incidents:write"))])
def create_incident_endpoint(
    request: IncidentCreateRequest,
    db: Session = Depends(get_db),
):
    try:
        incident = incident_service.create_incident(
            db, request.model_dump()
        )
    except ValueError as error:
        handle_validation_error(error)

    return {
        "message": "Incident created successfully",
        **incident_response(incident),
    }


@app.get("/incidents", dependencies=[Depends(require_permission("incidents:read"))])
def list_incidents_endpoint(db: Session = Depends(get_db)):
    incidents = incident_service.list_incidents(db)
    return [incident_response(item) for item in incidents]


@app.get("/incidents/{incident_id}", dependencies=[Depends(require_permission("incidents:read"))])
def get_incident_endpoint(
    incident_id: int,
    db: Session = Depends(get_db),
):
    incident = incident_service.get_incident_details(db, incident_id)
    ensure_record_exists(incident, "Incident")
    return incident_response(incident)


@app.patch("/incidents/{incident_id}", dependencies=[Depends(require_permission("incidents:write"))])
def update_incident_endpoint(
    incident_id: int,
    request: IncidentUpdateRequest,
    db: Session = Depends(get_db),
):
    data = request.model_dump(exclude_unset=True)

    if not data:
        raise HTTPException(
            status_code=400,
            detail="At least one field must be provided",
        )

    try:
        incident = incident_service.update_incident(
            db, incident_id, data
        )
    except ValueError as error:
        handle_validation_error(error)

    ensure_record_exists(incident, "Incident")
    return {
        "message": "Incident updated successfully",
        **incident_response(incident),
    }


@app.delete("/incidents/{incident_id}", dependencies=[Depends(require_permission("incidents:delete"))])
def delete_incident_endpoint(
    incident_id: int,
    db: Session = Depends(get_db),
):
    result = incident_service.delete_incident(db, incident_id)
    return ensure_deleted(result, "Incident")


# =====================================================
# RESOURCE MANAGEMENT
# =====================================================

@app.post("/resources", status_code=201, dependencies=[Depends(require_permission("resources:write"))])
def create_resource_endpoint(
    request: ResourceCreateRequest,
    db: Session = Depends(get_db),
):
    try:
        resource = resource_service.create_resource(
            db, request.model_dump()
        )
    except ValueError as error:
        handle_validation_error(error)

    return {
        "message": "Resource created successfully",
        **resource_response(resource),
    }


@app.get("/resources", dependencies=[Depends(require_permission("resources:read"))])
def list_resources_endpoint(db: Session = Depends(get_db)):
    resources = resource_service.list_resources(db)
    return [resource_response(item) for item in resources]


@app.get("/resources/{resource_id}", dependencies=[Depends(require_permission("resources:read"))])
def get_resource_endpoint(
    resource_id: int,
    db: Session = Depends(get_db),
):
    resource = resource_service.get_resource_details(db, resource_id)
    ensure_record_exists(resource, "Resource")
    return resource_response(resource)


@app.patch("/resources/{resource_id}", dependencies=[Depends(require_permission("resources:write"))])
def update_resource_endpoint(
    resource_id: int,
    request: ResourceUpdateRequest,
    db: Session = Depends(get_db),
):
    data = request.model_dump(exclude_unset=True)

    if not data:
        raise HTTPException(
            status_code=400,
            detail="At least one field must be provided",
        )

    try:
        resource = resource_service.update_resource(
            db, resource_id, data
        )
    except ValueError as error:
        handle_validation_error(error)

    ensure_record_exists(resource, "Resource")
    return {
        "message": "Resource updated successfully",
        **resource_response(resource),
    }


@app.delete("/resources/{resource_id}", dependencies=[Depends(require_permission("resources:delete"))])
def delete_resource_endpoint(
    resource_id: int,
    db: Session = Depends(get_db),
):
    result = resource_service.delete_resource(db, resource_id)
    return ensure_deleted(result, "Resource")


# =====================================================
# SHELTER MANAGEMENT
# =====================================================

@app.post("/shelters", status_code=201, dependencies=[Depends(require_permission("shelters:write"))])
def create_shelter_endpoint(
    request: ShelterCreateRequest,
    db: Session = Depends(get_db),
):
    try:
        shelter = shelter_service.create_shelter(
            db, request.model_dump()
        )
    except ValueError as error:
        handle_validation_error(error)

    return {
        "message": "Shelter created successfully",
        **shelter_response(shelter),
    }


@app.get("/shelters", dependencies=[Depends(require_permission("shelters:read"))])
def list_shelters_endpoint(db: Session = Depends(get_db)):
    shelters = shelter_service.list_shelters(db)
    return [shelter_response(item) for item in shelters]


@app.get("/shelters/{shelter_id}", dependencies=[Depends(require_permission("shelters:read"))])
def get_shelter_endpoint(
    shelter_id: int,
    db: Session = Depends(get_db),
):
    shelter = shelter_service.get_shelter_details(db, shelter_id)
    ensure_record_exists(shelter, "Shelter")
    return shelter_response(shelter)


@app.patch("/shelters/{shelter_id}", dependencies=[Depends(require_permission("shelters:write"))])
def update_shelter_endpoint(
    shelter_id: int,
    request: ShelterUpdateRequest,
    db: Session = Depends(get_db),
):
    data = request.model_dump(exclude_unset=True)

    if not data:
        raise HTTPException(
            status_code=400,
            detail="At least one field must be provided",
        )

    try:
        shelter = shelter_service.update_shelter(
            db, shelter_id, data
        )
    except ValueError as error:
        handle_validation_error(error)

    ensure_record_exists(shelter, "Shelter")
    return {
        "message": "Shelter updated successfully",
        **shelter_response(shelter),
    }


@app.delete("/shelters/{shelter_id}", dependencies=[Depends(require_permission("shelters:delete"))])
def delete_shelter_endpoint(
    shelter_id: int,
    db: Session = Depends(get_db),
):
    result = shelter_service.delete_shelter(db, shelter_id)
    return ensure_deleted(result, "Shelter")


# =====================================================
# EMERGENCY COORDINATION
# =====================================================

@app.post("/emergency/coordinate", dependencies=[Depends(require_permission("ai:use"))])
def coordinate_emergency(
    request: EmergencyRequest,
    db: Session = Depends(get_db),
):
    try:
        from src.workflows.supervisor_worker import (
            run_supervisor_worker
        )
        from src.services.multimodal_context import (
            collect_media_evidence,
            public_view,
        )

        # Multimodal intake: turn uploaded files into text for every agent.
        try:
            media_evidence = collect_media_evidence(db, request.attachment_ids)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error))

        # Multimodal RAG: add indexed evidence (images, video moments, documents)
        # that is relevant to the goal but was not attached to this request.
        from src.services.evidence_index_service import retrieve_for_goal

        # A pure weather question has nothing to do with previously indexed images, so
        # skip them: they only pull the answer off topic.
        from src.services.weather_service import is_weather_only, live_weather_evidence

        retrieved = (
            []
            if is_weather_only(request.goal)
            else retrieve_for_goal(
                db, request.goal, exclude_attachment_ids=set(request.attachment_ids)
            )
        )
        # Live weather for weather questions (the knowledge base has none).
        media_evidence = live_weather_evidence(request.goal) + media_evidence + retrieved

        resources = get_rag_resources()

        # Graph RAG: connected facts from the live operational knowledge graph.
        from src.services.knowledge_graph_service import context_for_goal

        graph_context = context_for_goal(db, request.goal)

        result = run_supervisor_worker(
            goal=request.goal,
            resources=resources,
            media_evidence=media_evidence,
            graph_context=graph_context,
        )

        return {
            "goal": result.get("goal", request.goal),
            "goal_status": result.get("goal_status", "unknown"),
            "final_response": result.get("final_response", ""),
            "analysis": result.get("analysis", ""),
            "validation_status": result.get(
                "validation_status", "unknown"
            ),
            "validation_reason": result.get(
                "validation_reason", ""
            ),
            "research_results": result.get(
                "research_results", []
            ),
            "blocked_results": result.get(
                "blocked_results", []
            ),
            "media_evidence": public_view(media_evidence),
            "graph_context": graph_context,
        }

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        from src.agents.agent_planner import TaskPlanningError

        if isinstance(error, TaskPlanningError):
            raise HTTPException(
                status_code=422,
                detail=str(error),
            )

        logger.exception("Emergency coordination failed")
        raise HTTPException(
            status_code=500,
            detail="Emergency coordination failed. Please try again later.",
        )
