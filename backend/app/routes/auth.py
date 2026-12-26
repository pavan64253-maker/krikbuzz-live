from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.database.connection import get_db
from app.models.models import User
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


# USER SIGNUP (always creates a fan account; public admin signup is disallowed)
@router.post("/signup", response_model=AuthResponse)
def signup(data: SignupRequest, db: Session = Depends(get_db)):
    normalized_email = data.email.strip().lower()
    cleaned_name = data.name.strip()

    if not cleaned_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Name is required",
        )

    existing_user = (
        db.query(User).filter(User.email == normalized_email).first()
    )

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    new_user = User(
        name=cleaned_name,
        email=normalized_email,
        password_hash=hash_password(data.password),
        role="fan",
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    token = create_access_token(
        {
            "sub": str(new_user.id),
            "role": new_user.role,
        }
    )

    return {
        "token": token,
        "user": new_user,
    }


# USER LOGIN
@router.post("/login", response_model=AuthResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    normalized_email = data.email.strip().lower()

    user = db.query(User).filter(User.email == normalized_email).first()

    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(
        {
            "sub": str(user.id),
            "role": user.role,
        }
    )

    return {
        "token": token,
        "user": user,
    }


@router.get("/me")
def get_my_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "role": current_user.role,
    }
