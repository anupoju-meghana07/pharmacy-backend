from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserLogin, UserRegister, Token, UserOut
from app.schemas.common import MessageResponse
from app.services.security import (
    verify_password, hash_password, create_access_token, is_authorized_admin_email
)
from app.services.auth_deps import get_current_user
from app.services.user_service import serialize_user_out

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register_customer(payload: UserRegister, db: Session = Depends(get_db)):
    """
    Registers a new PharmaCare customer account in MySQL.
    Strictly assigns CUSTOMER role; administrative access is never granted via self-registration.
    """
    clean_email = payload.email.strip().lower()

    if is_authorized_admin_email(clean_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This email is reserved and already registered. Please log in."
        )

    existing = db.query(User).filter(User.email == clean_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This email is already registered. Please log in."
        )

    base_username = clean_email.split("@")[0]
    username = base_username
    suffix = 1
    while db.query(User).filter(User.username == username).first():
        username = f"{base_username}_{suffix}"
        suffix += 1

    new_user = User(
        username=username,
        email=clean_email,
        password_hash=hash_password(payload.password),
        full_name=payload.name.strip(),
        role=UserRole.CUSTOMER,
        is_active=True
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    access_token = create_access_token(data={"sub": new_user.email, "role": new_user.role.value})
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=serialize_user_out(new_user)
    )


@router.post("/login", response_model=Token)
def login_user(credentials: UserLogin, db: Session = Depends(get_db)):
    """Authenticates customer or authorized administrator via email and bcrypt password."""
    clean_email = credentials.email.strip().lower()
    user = db.query(User).filter(User.email == clean_email).first()

    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password. Please verify your credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated."
        )

    is_admin = user.role == UserRole.ADMIN and is_authorized_admin_email(user.email)
    effective_role = UserRole.ADMIN.value if is_admin else UserRole.CUSTOMER.value

    access_token = create_access_token(data={"sub": user.email, "role": effective_role})
    return Token(
        access_token=access_token,
        token_type="bearer",
        user=serialize_user_out(user)
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    """Returns currently authenticated user profile."""
    return serialize_user_out(current_user)


@router.post("/logout", response_model=MessageResponse)
def logout_user(current_user: User = Depends(get_current_user)):
    """Confirms logout for authenticated session."""
    return MessageResponse(message=f"Logged out '{current_user.email}' successfully.", status="success")
