from sqlalchemy.orm import Session

from src.auth.models import User
from src.auth.security import hash_password, verify_password, create_access_token
from src.database.models import Hospital


VALID_ROLES = {"Coordinator", "Hospital", "Stakeholder"}


def create_user(
    db: Session,
    username: str,
    password: str,
    role: str,
    hospital_id: int | None = None,
) -> User:
    username = username.strip()

    if not username or len(username) > 80:
        raise ValueError("Username must contain 1–80 characters")
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters")
    if role not in VALID_ROLES:
        raise ValueError("Invalid role")

    if role == "Hospital":
        if hospital_id is None:
            raise ValueError("Hospital users must be assigned a hospital_id")
        hospital = db.query(Hospital).filter(
            Hospital.hospital_id == hospital_id
        ).first()
        if hospital is None:
            raise ValueError("The specified hospital does not exist")
    elif hospital_id is not None:
        raise ValueError("Only Hospital users can be assigned a hospital_id")

    if db.query(User).filter(User.username == username).first():
        raise ValueError("Username already exists")

    user = User(
        username=username,
        password_hash=hash_password(password),
        role=role,
        hospital_id=hospital_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, username: str, password: str):
    user = db.query(User).filter(User.username == username.strip()).first()
    if (
        not user
        or not user.is_active
        or not verify_password(password, user.password_hash)
    ):
        return None
    if user.role == "Hospital" and user.hospital_id is None:
        return None
    return user


def login(db: Session, username: str, password: str) -> dict | None:
    user = authenticate_user(db, username, password)
    if not user:
        return None

    return {
        "access_token": create_access_token(user.username, user.role),
        "token_type": "bearer",
        "username": user.username,
        "role": user.role,
    }
