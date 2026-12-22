"""Audit trail. Writing an audit row must never break the request being audited."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from src.database.models import AuditLog

logger = logging.getLogger(__name__)

MAX_DETAIL = 1000
MAX_LIMIT = 500
# Never log these paths' bodies or query strings; only method, path and status are kept.
SKIPPED_PATHS = ("/health", "/docs", "/openapi.json", "/redoc")


def record(
    db: Session,
    action: str,
    username: str | None = None,
    role: str | None = None,
    method: str | None = None,
    path: str | None = None,
    status_code: int | None = None,
    detail: str | None = None,
) -> None:
    try:
        db.add(AuditLog(
            action=action[:60], username=username, role=role, method=method,
            path=(path or "")[:200] or None, status_code=status_code,
            detail=(detail or "")[:MAX_DETAIL] or None,
        ))
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Could not write the audit log")


def list_entries(db: Session, limit: int = 100, username: str | None = None, action: str | None = None) -> list[AuditLog]:
    query = db.query(AuditLog)
    if username:
        query = query.filter(AuditLog.username == username)
    if action:
        query = query.filter(AuditLog.action == action)
    return query.order_by(AuditLog.audit_id.desc()).limit(max(1, min(limit, MAX_LIMIT))).all()


def entry_response(item: AuditLog) -> dict:
    return {
        "audit_id": item.audit_id, "created_at": item.created_at, "username": item.username,
        "role": item.role, "action": item.action, "method": item.method, "path": item.path,
        "status_code": item.status_code, "detail": item.detail,
    }
