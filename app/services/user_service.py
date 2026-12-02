from typing import List, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
from fastapi import HTTPException, status
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserUpdate, UserOut
from app.services.security import hash_password, is_authorized_admin_email


def serialize_user_out(user: User) -> UserOut:
    is_admin = user.role == UserRole.ADMIN and is_authorized_admin_email(user.email)
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=UserRole.ADMIN if is_admin else UserRole.CUSTOMER,
        is_active=user.is_active,
        is_authorized_admin=is_admin,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def get_users(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    role: Optional[UserRole] = None,
    is_active: Optional[bool] = None
) -> Tuple[List[UserOut], int]:
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    if search:
        search_fmt = f"%{search}%"
        query = query.filter(
            or_(
                User.username.ilike(search_fmt),
                User.email.ilike(search_fmt),
                User.full_name.ilike(search_fmt),
            )
        )

    total = query.count()
    items = query.order_by(User.created_at.desc()).offset(skip).limit(limit).all()
    return [serialize_user_out(u) for u in items], total


def get_user_by_id(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} not found."
        )
    return user


def create_user(db: Session, user_in: UserCreate) -> UserOut:
    clean_email = user_in.email.strip().lower()
    if db.query(User).filter(User.email == clean_email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Email '{clean_email}' is already registered."
        )

    base_username = (user_in.username or clean_email.split("@")[0]).strip().lower()
    username = base_username
    suffix = 1
    while db.query(User).filter(User.username == username).first():
        username = f"{base_username}_{suffix}"
        suffix += 1

    # Strict Admin Lock: only authorized admin email can hold ADMIN role
    assigned_role = UserRole.ADMIN if is_authorized_admin_email(clean_email) else UserRole.CUSTOMER

    user = User(
        username=username,
        email=clean_email,
        password_hash=hash_password(user_in.password),
        full_name=user_in.full_name.strip(),
        role=assigned_role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return serialize_user_out(user)


def update_user(db: Session, user_id: int, user_in: UserUpdate) -> UserOut:
    user = get_user_by_id(db, user_id)

    if user_in.email and user_in.email.strip().lower() != user.email.lower():
        if is_authorized_admin_email(user.email):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Primary Administrator email cannot be reassigned."
            )
        clean_email = user_in.email.strip().lower()
        existing = db.query(User).filter(User.email == clean_email, User.id != user_id).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Email '{clean_email}' is already in use."
            )
        user.email = clean_email

    if user_in.full_name is not None:
        user.full_name = user_in.full_name.strip()
    if user_in.is_active is not None:
        if is_authorized_admin_email(user.email) and not user_in.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Primary Administrator account cannot be deactivated."
            )
        user.is_active = user_in.is_active
    if user_in.password:
        user.password_hash = hash_password(user_in.password)

    db.commit()
    db.refresh(user)
    return serialize_user_out(user)


def deactivate_user(db: Session, user_id: int) -> UserOut:
    user = get_user_by_id(db, user_id)
    if is_authorized_admin_email(user.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Primary Administrator account cannot be deactivated."
        )
    user.is_active = False
    db.commit()
    db.refresh(user)
    return serialize_user_out(user)
