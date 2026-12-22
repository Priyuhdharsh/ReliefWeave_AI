
from sqlalchemy import (
    Column,
    Integer,
    Float,
    String,
    Text,
    DateTime,
    ForeignKey,
    LargeBinary,
    CheckConstraint
)
from sqlalchemy.sql import func

from src.database.database import Base


# =====================================================
# HOSPITAL MODEL
# =====================================================

class Hospital(Base):

    __tablename__ = "hospitals"

    hospital_id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    hospital_name = Column(
        String(150),
        nullable=False
    )

    total_beds = Column(
        Integer,
        nullable=False
    )

    available_beds = Column(
        Integer,
        nullable=False
    )

    status = Column(
        String(20),
        nullable=False,
        default="AVAILABLE"
    )

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    __table_args__ = (
        CheckConstraint("total_beds >= 0"),
        CheckConstraint("available_beds >= 0"),
        CheckConstraint(
            "available_beds <= total_beds"
        ),
    )


# =====================================================
# INCIDENT MODEL
# =====================================================

class Incident(Base):

    __tablename__ = "incidents"

    incident_id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    title = Column(
        String(200),
        nullable=False
    )

    description = Column(
        Text,
        nullable=False
    )

    location = Column(
        String(200),
        nullable=False
    )

    severity = Column(
        String(20),
        nullable=False,
        default="MEDIUM"
    )

    affected_people = Column(
        Integer,
        nullable=False,
        default=0
    )

    status = Column(
        String(30),
        nullable=False,
        default="REPORTED"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    __table_args__ = (
        CheckConstraint("affected_people >= 0"),
    )


# =====================================================
# RESOURCE MODEL
# =====================================================

class Resource(Base):

    __tablename__ = "resources"

    resource_id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    resource_name = Column(
        String(150),
        nullable=False
    )

    category = Column(
        String(100),
        nullable=False
    )

    quantity = Column(
        Integer,
        nullable=False
    )

    available_quantity = Column(
        Integer,
        nullable=False
    )

    location = Column(
        String(200),
        nullable=False
    )

    status = Column(
        String(30),
        nullable=False,
        default="AVAILABLE"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    __table_args__ = (
        CheckConstraint("quantity >= 0"),
        CheckConstraint("available_quantity >= 0"),
        CheckConstraint(
            "available_quantity <= quantity"
        ),
    )


# =====================================================
# SHELTER MODEL
# =====================================================

class Shelter(Base):

    __tablename__ = "shelters"

    shelter_id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    shelter_name = Column(
        String(150),
        nullable=False
    )

    location = Column(
        String(200),
        nullable=False
    )

    capacity = Column(
        Integer,
        nullable=False
    )

    occupied_count = Column(
        Integer,
        nullable=False,
        default=0
    )

    status = Column(
        String(30),
        nullable=False,
        default="OPEN"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    __table_args__ = (
        CheckConstraint("capacity >= 0"),
        CheckConstraint("occupied_count >= 0"),
        CheckConstraint(
            "occupied_count <= capacity"
        ),
    )


# =====================================================
# ATTACHMENT (MULTIMODAL EVIDENCE) MODEL
# =====================================================

class Attachment(Base):
    """An uploaded image, short video or document, optionally linked to an incident."""

    __tablename__ = "attachments"

    attachment_id = Column(Integer, primary_key=True, index=True)

    incident_id = Column(
        Integer,
        ForeignKey("incidents.incident_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    original_name = Column(String(150), nullable=False)
    stored_name = Column(String(80), nullable=False, unique=True)
    media_type = Column(String(20), nullable=False)  # image | video | document
    mime_type = Column(String(100), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    uploaded_by = Column(String(80), nullable=False)
    note = Column(String(500), nullable=True)

    # not_analyzed | completed | failed | unavailable
    analysis_status = Column(String(20), nullable=False, default="not_analyzed")
    ai_summary = Column(Text, nullable=True)
    analyzed_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


# =====================================================
# EVIDENCE CHUNK (SEARCHABLE MULTIMODAL EVIDENCE)
# =====================================================

class EvidenceChunk(Base):
    """One searchable piece of an approved attachment.

    The text is what the AI extracted from the file (an image caption, a video
    keyframe caption, or a page/section of a document). The embedding is stored so
    the search index can be rebuilt without calling the embedding service again.
    """

    __tablename__ = "evidence_chunks"

    chunk_id = Column(Integer, primary_key=True, index=True)

    attachment_id = Column(
        Integer,
        ForeignKey("attachments.attachment_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    chunk_index = Column(Integer, nullable=False)
    modality = Column(String(20), nullable=False)  # image | video | document
    locator = Column(String(60), nullable=False)  # "image", "page 3", "t=12s", "section 2"
    text = Column(Text, nullable=False)

    embedding = Column(LargeBinary, nullable=False)  # float32 vector
    embedding_model = Column(String(120), nullable=False)

    indexed_by = Column(String(80), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


# =====================================================
# AUDIT LOG
# =====================================================

class AuditLog(Base):
    """Who did what and when: every write request and every AI review decision."""

    __tablename__ = "audit_logs"

    audit_id = Column(Integer, primary_key=True, index=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    username = Column(String(80), nullable=True)  # null when the request was not signed in
    role = Column(String(30), nullable=True)
    action = Column(String(60), nullable=False)  # e.g. "request", "recommendation.approved"
    method = Column(String(10), nullable=True)
    path = Column(String(200), nullable=True)
    status_code = Column(Integer, nullable=True)
    detail = Column(Text, nullable=True)
