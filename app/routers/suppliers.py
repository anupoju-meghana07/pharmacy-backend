import math
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.schemas.supplier import SupplierCreate, SupplierUpdate, SupplierOut
from app.schemas.common import PaginatedResponse, MessageResponse
from app.services.supplier_service import (
    get_suppliers, get_supplier_by_id, create_supplier,
    update_supplier, delete_or_deactivate_supplier, get_supplier_performance
)
from app.services.auth_deps import require_admin

router = APIRouter(prefix="/api/suppliers", tags=["Admin - Suppliers"])


@router.get("", response_model=PaginatedResponse[SupplierOut])
def list_suppliers(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    search: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    skip = (page - 1) * page_size
    items, total = get_suppliers(db, skip=skip, limit=page_size, search=search, is_active=is_active)
    total_pages = math.ceil(total / page_size) if total > 0 else 1
    return {"items": items, "total": total, "page": page, "page_size": page_size, "total_pages": total_pages}


@router.get("/{supplier_id}", response_model=SupplierOut)
def read_supplier(
    supplier_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return get_supplier_by_id(db, supplier_id)


@router.get("/{supplier_id}/performance")
def read_supplier_performance(
    supplier_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return get_supplier_performance(db, supplier_id)


@router.post("", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
def add_supplier(
    supplier_in: SupplierCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return create_supplier(db, supplier_in)


@router.put("/{supplier_id}", response_model=SupplierOut)
def modify_supplier(
    supplier_id: int,
    supplier_in: SupplierUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return update_supplier(db, supplier_id, supplier_in)


@router.delete("/{supplier_id}", response_model=MessageResponse)
def remove_supplier(
    supplier_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    was_deleted = delete_or_deactivate_supplier(db, supplier_id)
    if was_deleted:
        return {"message": f"Supplier {supplier_id} deleted successfully."}
    return {"message": f"Supplier {supplier_id} has existing history; deactivated."}
