import math
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.schemas.medicine import MedicineCreate, MedicineUpdate, MedicineWithStock
from app.schemas.common import PaginatedResponse, MessageResponse
from app.services.medicine_service import (
    get_medicines, get_medicine_by_id, create_medicine,
    update_medicine, delete_or_deactivate_medicine
)
from app.services.auth_deps import require_admin

router = APIRouter(prefix="/api/medicines", tags=["Admin - Medicines"])


@router.get("", response_model=PaginatedResponse[MedicineWithStock])
def list_medicines(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    search: Optional[str] = Query(None),
    category_id: Optional[int] = Query(None),
    is_active: Optional[bool] = Query(None),
    is_low_stock: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    skip = (page - 1) * page_size
    items, total = get_medicines(
        db,
        skip=skip,
        limit=page_size,
        search=search,
        category_id=category_id,
        is_active=is_active,
        is_low_stock=is_low_stock
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 1
    return {"items": items, "total": total, "page": page, "page_size": page_size, "total_pages": total_pages}


@router.get("/{medicine_id}", response_model=MedicineWithStock)
def read_medicine(
    medicine_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return get_medicine_by_id(db, medicine_id)


@router.post("", response_model=MedicineWithStock, status_code=status.HTTP_201_CREATED)
def add_medicine(
    medicine_in: MedicineCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    med = create_medicine(db, medicine_in)
    return get_medicine_by_id(db, med.id)


@router.put("/{medicine_id}", response_model=MedicineWithStock)
def modify_medicine(
    medicine_id: int,
    medicine_in: MedicineUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    med = update_medicine(db, medicine_id, medicine_in)
    return get_medicine_by_id(db, med.id)


@router.delete("/{medicine_id}", response_model=MessageResponse)
def remove_medicine(
    medicine_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    was_deleted = delete_or_deactivate_medicine(db, medicine_id)
    if was_deleted:
        return {"message": f"Medicine {medicine_id} deleted successfully."}
    return {"message": f"Medicine {medicine_id} has batch/sales history; deactivated to protect audit integrity."}
