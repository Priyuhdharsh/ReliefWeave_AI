from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from src.database.database import get_db
from src.schemas.auth import LoginRequest, TokenResponse, UserResponse
from src.auth.service import login
from src.auth.permissions import get_current_user
from src.auth.models import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login_endpoint(request: LoginRequest, db: Session = Depends(get_db)):
    result = login(db, request.username, request.password)
    if not result:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password", headers={"WWW-Authenticate": "Bearer"})
    return result


@router.get("/me", response_model=UserResponse)
def current_user_endpoint(user: User = Depends(get_current_user)):
    return user
