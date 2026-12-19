
"""Retrieve operational database records as evidence for ReliefWeave AI agents.

This module is read-only. It does not create, update, or delete records.
"""

import re
from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import Session

from src.database.repository import (
    get_all_hospitals,
    get_all_incidents,
    get_all_resources,
    get_all_shelters,
)


def _format_value(value: Any) -> str:
    """Convert database values into readable evidence text."""

    if value is None:
        return "Not recorded"

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    return str(value)


def _record_to_evidence(
    record: Any,
    entity_type: str,
    id_field: str,
    name_field: str,
    fields: list[str],
) -> dict:
    """Convert one SQLAlchemy record into a standard evidence dictionary."""

    record_id = getattr(record, id_field)
    record_name = getattr(record, name_field, None)

    lines = [
        f"Record type: {entity_type}",
        f"Record ID: {record_id}",
        f"Name: {_format_value(record_name)}",
    ]

    for field in fields:
        value = getattr(record, field, None)
        lines.append(f"{field}: {_format_value(value)}")

    return {
        "content": "\n".join(lines),
        "source": f"database:{entity_type.lower()}:{record_id}",
        "score": 0.0,
    }


def _tokenize(text: str) -> set[str]:
    """Extract normalized words for simple query-to-record matching."""

    return {
        token
        for token in re.findall(r"[a-zA-Z0-9]+", text.lower())
        if len(token) > 1
    }


def _calculate_relevance(query: str, content: str) -> float:
    """Calculate simple keyword overlap between query and database evidence."""

    query_tokens = _tokenize(query)
    content_tokens = _tokenize(content)

    if not query_tokens or not content_tokens:
        return 0.0

    matched_tokens = query_tokens.intersection(content_tokens)

    return len(matched_tokens) / len(query_tokens)


def collect_operational_evidence(
    db: Session,
    query: str,
    top_k: int = 10,
) -> list[dict]:
    """
    Collect relevant incident, hospital, resource and shelter records.

    The function reads existing database records and returns evidence in
    the same content/source/score format used by the Research Agent.

    Records with no matching query keywords are not returned.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query cannot be empty.")

    # bool is a subclass of int in Python, so reject it explicitly.
    if (
        isinstance(top_k, bool)
        or not isinstance(top_k, int)
        or not 1 <= top_k <= 100
    ):
        raise ValueError("top_k must be between 1 and 100.")

    records = []

    # 1. Incident records
    for item in get_all_incidents(db):
        records.append(
            _record_to_evidence(
                record=item,
                entity_type="Incident",
                id_field="incident_id",
                name_field="title",
                fields=[
                    "description",
                    "location",
                    "severity",
                    "affected_people",
                    "status",
                    "created_at",
                    "latitude",
                    "longitude",
                ],
            )
        )

    # 2. Hospital records
    for item in get_all_hospitals(db):
        records.append(
            _record_to_evidence(
                record=item,
                entity_type="Hospital",
                id_field="hospital_id",
                name_field="hospital_name",
                fields=[
                    "total_beds",
                    "available_beds",
                    "status",
                    "latitude",
                    "longitude",
                ],
            )
        )

    # 3. Resource records
    for item in get_all_resources(db):
        records.append(
            _record_to_evidence(
                record=item,
                entity_type="Resource",
                id_field="resource_id",
                name_field="resource_name",
                fields=[
                    "category",
                    "quantity",
                    "available_quantity",
                    "location",
                    "status",
                    "created_at",
                    "latitude",
                    "longitude",
                ],
            )
        )

    # 4. Shelter records
    for item in get_all_shelters(db):
        records.append(
            _record_to_evidence(
                record=item,
                entity_type="Shelter",
                id_field="shelter_id",
                name_field="shelter_name",
                fields=[
                    "location",
                    "capacity",
                    "occupied_count",
                    "status",
                    "created_at",
                    "latitude",
                    "longitude",
                ],
            )
        )

    # 5. Match records against the Research Agent's task.
    relevant_records = []

    for evidence in records:
        score = _calculate_relevance(
            query=query,
            content=evidence["content"],
        )

        if score > 0:
            evidence["score"] = round(score, 4)
            relevant_records.append(evidence)

    # 6. Return the most relevant records first.
    relevant_records.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return relevant_records[:top_k]
