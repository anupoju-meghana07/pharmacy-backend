import math
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryUpdate, CategoryOut
from app.schemas.common import PaginatedResponse, MessageResponse
from app.services.category_service import (
    get_categories, get_category_by_id, create_category,
    update_category, delete_or_deactivate_category
)
from app.services.auth_deps import require_admin

router = APIRouter(prefix="/api/categories", tags=["Admin - Categories"])


@router.get("", response_model=PaginatedResponse[CategoryOut])
def list_categories(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    search: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    skip = (page - 1) * page_size
    items, total = get_categories(db, skip=skip, limit=page_size, search=search, is_active=is_active)
    total_pages = math.ceil(total / page_size) if total > 0 else 1
    return {"items": items, "total": total, "page": page, "page_size": page_size, "total_pages": total_pages}


@router.get("/{category_id}", response_model=CategoryOut)
def read_category(
    category_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return get_category_by_id(db, category_id)


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def add_category(
    category_in: CategoryCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return create_category(db, category_in)


@router.put("/{category_id}", response_model=CategoryOut)
def modify_category(
    category_id: int,
    category_in: CategoryUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return update_category(db, category_id, category_in)


@router.delete("/{category_id}", response_model=MessageResponse)
def remove_category(
    category_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    was_deleted = delete_or_deactivate_category(db, category_id)
    if was_deleted:
        return {"message": f"Category {category_id} deleted successfully."}
    return {"message": f"Category {category_id} has linked medicines; deactivated to protect records."}
