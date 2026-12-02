import math
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserUpdate, UserOut
from app.schemas.common import PaginatedResponse, MessageResponse
from app.services.user_service import (
    get_users, get_user_by_id, create_user, update_user, deactivate_user, serialize_user_out
)
from app.services.auth_deps import require_admin

router = APIRouter(prefix="/api/users", tags=["Admin - Users"])


@router.get("", response_model=PaginatedResponse[UserOut])
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    search: Optional[str] = Query(None),
    role: Optional[UserRole] = Query(None),
    is_active: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    skip = (page - 1) * page_size
    items, total = get_users(db, skip=skip, limit=page_size, search=search, role=role, is_active=is_active)
    total_pages = math.ceil(total / page_size) if total > 0 else 1
    return {"items": items, "total": total, "page": page, "page_size": page_size, "total_pages": total_pages}


@router.get("/{user_id}", response_model=UserOut)
def read_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return serialize_user_out(get_user_by_id(db, user_id))


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def add_user(
    user_in: UserCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return create_user(db, user_in)


@router.put("/{user_id}", response_model=UserOut)
def modify_user(
    user_id: int,
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return update_user(db, user_id, user_in)


@router.delete("/{user_id}", response_model=MessageResponse)
def remove_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    deactivate_user(db, user_id)
    return {"message": f"User account {user_id} has been deactivated."}
