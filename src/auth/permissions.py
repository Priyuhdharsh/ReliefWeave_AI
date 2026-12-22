from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from src.auth.models import User
from src.auth.security import decode_access_token
from src.database.database import get_db


bearer_scheme = HTTPBearer(auto_error=True)


ROLE_PERMISSIONS = {
    "Coordinator": {
        "dashboard:read",
        "incidents:read",
        "incidents:write",
        "incidents:delete",
        "resources:read",
        "resources:write",
        "resources:delete",
        "hospitals:read",
        "hospitals:write",
        "hospitals:create",
        "hospitals:delete",
        "shelters:read",
        "shelters:write",
        "shelters:delete",
        "ai:use",
        "agents:read",
        "rag:read",
        "evaluations:read",
        "evaluations:run",
        "analytics:read",
        "reports:read",
        "mcp:read",
        "settings:manage",
        "audit:read",
        "evidence:read",
        "evidence:write",
        "evidence:analyze",
        "evidence:delete",
        "evidence:index",
        "graph:read",
        "graph:build",
    },
    "Hospital": {
        "dashboard:read",
        "incidents:read",
        "resources:read",
        "hospitals:read",
        "hospitals:write",
        "shelters:read",
        "reports:read",
        "evidence:read",
        "evidence:write",
    },
    "Stakeholder": {
        "dashboard:read",
        "incidents:read",
        "resources:read",
        "hospitals:read",
        "shelters:read",
        "analytics:read",
        "reports:read",
        "evidence:read",
        "graph:read",
    },
}


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    payload = decode_access_token(credentials.credentials)
    username = payload.get("sub")

    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token",
        )

    user = db.query(User).filter(User.username == username).first()

    if (
        user is None
        or not user.is_active
        or user.role != payload.get("role")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is inactive or token is no longer valid",
        )

    return user


def require_permission(permission: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if permission not in ROLE_PERMISSIONS.get(user.role, set()):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return user

    return checker
