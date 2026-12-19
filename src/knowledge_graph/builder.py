"""Build the ReliefWeave knowledge graph.

Construction is deterministic (no LLM calls): entities come from the operational
database and the knowledge-base documents, and relationships come from shared
locations, shared need categories and geographic proximity.

Node ids look like ``incident:3``, ``hospital:1``, ``location:kochi`` or
``category:medical``. Edges carry a ``relation`` name and a ``weight`` (0-1).
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Iterable

import networkx as nx
from sqlalchemy.orm import Session

from src.database.models import Attachment, Hospital, Incident, Resource, Shelter

DEFAULT_NEAR_KM = 25.0
DEFAULT_MAX_NEAR_PER_TYPE = 3
SUMMARY_MAX_CHARS = 240

# Needs the knowledge base covers. Matches the files in data/documents.
CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "food": ("food", "meal", "meals", "ration", "rations", "hunger", "nutrition", "grain", "rice"),
    "water": ("water", "drinking", "sanitation", "hygiene", "purification"),
    "medical": (
        "medical", "medicine", "medicines", "hospital", "injured", "injury",
        "injuries", "doctor", "doctors", "health", "ambulance", "first aid", "patients",
    ),
    "shelter": (
        "shelter", "shelters", "homeless", "displaced", "housing", "tent", "tents",
        "evacuation", "accommodation",
    ),
    "volunteer": ("volunteer", "volunteers", "manpower", "rescue team"),
}

_CATEGORY_PATTERNS = {
    name: re.compile(r"\b(?:" + "|".join(re.escape(word) for word in words) + r")\b", re.IGNORECASE)
    for name, words in CATEGORY_KEYWORDS.items()
}


def detect_categories(text: str | None) -> list[str]:
    """Return the need categories mentioned in text, in a stable order."""
    if not text:
        return []
    return [name for name, pattern in _CATEGORY_PATTERNS.items() if pattern.search(text)]


def slugify(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius * math.asin(min(1.0, math.sqrt(a)))


def _clip(text: str | None, limit: int = SUMMARY_MAX_CHARS) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _has_coordinates(record) -> bool:
    return getattr(record, "latitude", None) is not None and getattr(record, "longitude", None) is not None


def _add_node(graph: nx.MultiDiGraph, node_id: str, node_type: str, label: str, summary: str, **extra) -> None:
    if node_id in graph:
        return
    graph.add_node(node_id, node_type=node_type, label=label, summary=summary, **extra)


def _add_edge(graph: nx.MultiDiGraph, source: str, target: str, relation: str, weight: float = 1.0, **extra) -> None:
    if source == target or graph.has_edge(source, target, key=relation):
        return
    graph.add_edge(source, target, key=relation, relation=relation, weight=round(weight, 3), **extra)


def _location_node(graph: nx.MultiDiGraph, name: str | None) -> str | None:
    key = slugify(name)
    if not key:
        return None
    node_id = f"location:{key}"
    _add_node(graph, node_id, "location", (name or key).strip(), f"Location: {(name or key).strip()}")
    return node_id


def _category_node(graph: nx.MultiDiGraph, category: str) -> str:
    node_id = f"category:{category}"
    _add_node(graph, node_id, "category", category, f"Need category: {category}")
    return node_id


def build_graph_from_records(
    incidents: Iterable = (),
    hospitals: Iterable = (),
    shelters: Iterable = (),
    resources: Iterable = (),
    attachments: Iterable = (),
    documents: Iterable[dict] = (),
    near_km: float = DEFAULT_NEAR_KM,
    max_near_per_type: int = DEFAULT_MAX_NEAR_PER_TYPE,
) -> nx.MultiDiGraph:
    """Build the graph from record objects (ORM rows or any object with the same fields)."""
    incidents = list(incidents)
    graph = nx.MultiDiGraph()
    facilities: list[tuple[str, object, str]] = []  # (node id, record, node_type)

    for item in incidents:
        node_id = f"incident:{item.incident_id}"
        _add_node(
            graph, node_id, "incident", f"Incident #{item.incident_id}: {item.title}",
            f"Incident #{item.incident_id} '{item.title}' at {item.location}: severity {item.severity}, "
            f"{item.affected_people} people affected, status {item.status}. {_clip(item.description, 140)}",
            severity=item.severity, status=item.status, affected_people=item.affected_people,
            latitude=item.latitude, longitude=item.longitude, source="database",
        )
        location = _location_node(graph, item.location)
        if location:
            _add_edge(graph, node_id, location, "LOCATED_IN", 1.0)
        for category in detect_categories(f"{item.title} {item.description}"):
            _add_edge(graph, node_id, _category_node(graph, category), "NEEDS", 0.8)

    for item in hospitals:
        node_id = f"hospital:{item.hospital_id}"
        _add_node(
            graph, node_id, "hospital", item.hospital_name,
            f"Hospital '{item.hospital_name}': {item.available_beds}/{item.total_beds} beds available, "
            f"status {item.status}.",
            available_beds=item.available_beds, total_beds=item.total_beds, status=item.status,
            latitude=item.latitude, longitude=item.longitude, source="database",
        )
        _add_edge(graph, node_id, _category_node(graph, "medical"), "PROVIDES", 0.8)
        facilities.append((node_id, item, "hospital"))

    for item in shelters:
        node_id = f"shelter:{item.shelter_id}"
        _add_node(
            graph, node_id, "shelter", item.shelter_name,
            f"Shelter '{item.shelter_name}' at {item.location}: {item.occupied_count}/{item.capacity} occupied, "
            f"status {item.status}.",
            capacity=item.capacity, occupied_count=item.occupied_count, status=item.status,
            latitude=item.latitude, longitude=item.longitude, source="database",
        )
        location = _location_node(graph, item.location)
        if location:
            _add_edge(graph, node_id, location, "LOCATED_IN", 1.0)
        _add_edge(graph, node_id, _category_node(graph, "shelter"), "PROVIDES", 0.8)
        facilities.append((node_id, item, "shelter"))

    for item in resources:
        node_id = f"resource:{item.resource_id}"
        _add_node(
            graph, node_id, "resource", item.resource_name,
            f"Resource '{item.resource_name}' ({item.category}) at {item.location}: "
            f"{item.available_quantity}/{item.quantity} available, status {item.status}.",
            category=item.category, available_quantity=item.available_quantity, status=item.status,
            latitude=item.latitude, longitude=item.longitude, source="database",
        )
        location = _location_node(graph, item.location)
        if location:
            _add_edge(graph, node_id, location, "LOCATED_IN", 1.0)
        categories = detect_categories(f"{item.category} {item.resource_name}") or [slugify(item.category)]
        for category in filter(None, categories):
            _add_edge(graph, node_id, _category_node(graph, category), "PROVIDES", 0.8)
        facilities.append((node_id, item, "resource"))

    # Proximity: link each incident to its nearest facilities of each type.
    for incident in incidents:
        if not _has_coordinates(incident):
            continue
        incident_id = f"incident:{incident.incident_id}"
        by_type: dict[str, list[tuple[float, str]]] = {}
        for node_id, record, node_type in facilities:
            if not _has_coordinates(record):
                continue
            distance = haversine_km(incident.latitude, incident.longitude, record.latitude, record.longitude)
            if distance <= near_km:
                by_type.setdefault(node_type, []).append((distance, node_id))
        for candidates in by_type.values():
            for distance, node_id in sorted(candidates)[:max_near_per_type]:
                _add_edge(
                    graph, incident_id, node_id, "NEAR", max(0.3, 1 - distance / near_km),
                    distance_km=round(distance, 1),
                )

    for item in attachments:
        if item.incident_id is None or f"incident:{item.incident_id}" not in graph:
            continue
        node_id = f"evidence:{item.attachment_id}"
        completed = getattr(item, "analysis_status", None) == "completed" and item.ai_summary
        summary = f"Uploaded {item.media_type} '{item.original_name}'"
        if completed:
            summary += f" (AI-extracted, unverified): {_clip(item.ai_summary, 160)}"
        _add_node(graph, node_id, "evidence", item.original_name, summary, media_type=item.media_type, source="database")
        _add_edge(graph, f"incident:{item.incident_id}", node_id, "HAS_EVIDENCE", 0.9)

    for document in documents:
        name = document.get("source", "document")
        node_id = f"document:{slugify(name).replace(' ', '_')}"
        text = document.get("text", "")
        _add_node(
            graph, node_id, "document", name.replace("_", " "),
            f"Knowledge document '{name.replace('_', ' ')}': {_clip(text, 180)}",
            excerpt=_clip(text, 600), source="knowledge_base",
        )
        for category in detect_categories(f"{name} {text}"):
            _add_edge(graph, node_id, _category_node(graph, category), "COVERS", 0.6)

    return graph


def load_knowledge_documents(directory: Path | None = None) -> list[dict]:
    """Read the knowledge-base text files used by the RAG pipeline."""
    directory = directory or Path(__file__).resolve().parents[2] / "data" / "documents"
    if not directory.exists():
        return []
    return [
        {"source": path.stem, "text": path.read_text(encoding="utf-8", errors="ignore")}
        for path in sorted(directory.glob("*.txt"))
    ]


def build_graph(db: Session, documents: list[dict] | None = None, **options) -> nx.MultiDiGraph:
    """Build the graph from the live database plus the knowledge-base documents."""
    return build_graph_from_records(
        incidents=db.query(Incident).all(),
        hospitals=db.query(Hospital).all(),
        shelters=db.query(Shelter).all(),
        resources=db.query(Resource).all(),
        attachments=db.query(Attachment).all(),
        documents=load_knowledge_documents() if documents is None else documents,
        **options,
    )
