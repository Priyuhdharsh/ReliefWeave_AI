from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from src.database.database import get_db
from src.auth.models import User
from src.auth.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

ROLE_PERMISSIONS = {
    "Coordinator": {"dashboard:read", "incidents:read", "incidents:write", "resources:read", "resources:write", "hospitals:read", "hospitals:write", "shelters:read", "shelters:write", "ai:use", "agents:read", "rag:read", "evaluations:read", "analytics:read", "reports:read", "mcp:read", "settings:manage", "audit:read"},
    "Hospital": {"dashboard:read", "incidents:read", "resources:read", "hospitals:read", "hospitals:write", "shelters:read", "reports:read"},
    "Stakeholder": {"dashboard:read", "incidents:read", "resources:read", "hospitals:read", "shelters:read", "analytics:read", "reports:read"},
}


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    payload = decode_access_token(token)
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from src.database.database import get_db
from src.auth.models import User
from src.auth.security import decode_access_token


bearer_scheme = HTTPBearer(auto_error=True)


ROLE_PERMISSIONS = {
    "Coordinator": {
        "dashboard:read",
        "incidents:read",
        "incidents:write",
        "resources:read",
        "resources:write",
        "hospitals:read",
        "hospitals:write",
        "shelters:read",
        "shelters:write",
        "ai:use",
        "agents:read",
        "rag:read",
        "evaluations:read",
        "analytics:read",
        "reports:read",
        "mcp:read",
        "settings:manage",
        "audit:read",
    },
    "Hospital": {
        "dashboard:read",
        "incidents:read",
        "resources:read",
        "hospitals:read",
        "hospitals:write",
        "shelters:read",
        "reports:read",
    },
    "Stakeholder": {
        "dashboard:read",
        "incidents:read",
        "resources:read",
        "hospitals:read",
        "shelters:read",
        "analytics:read",
        "reports:read",
    },
}


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:

    token = credentials.credentials
    payload = decode_access_token(token)

    username = payload.get("sub")

    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token",
        )

    user = (
        db.query(User)
        .filter(User.username == username)
        .first()
    )

    if (
        not user
        or not user.is_active
        or user.role != payload.get("role")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User is inactive or token is no longer valid",
        )

    return user


def require_permission(permission: str):

    def checker(
        user: User = Depends(get_current_user),
    ) -> User:

        if permission not in ROLE_PERMISSIONS.get(user.role, set()):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )

        return user

    return checker

    username = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail="Invalid access token")
    user = db.query(User).filter(User.username == username).first()
    if not user or not user.is_active or user.role != payload.get("role"):
        raise HTTPException(status_code=401, detail="User is inactive or token is no longer valid")
    return user


def require_permission(permission: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if permission not in ROLE_PERMISSIONS.get(user.role, set()):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to perform this action")
        return user
    return checker
