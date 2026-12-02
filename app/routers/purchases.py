import math
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.purchase import PurchaseStatus
from app.schemas.purchase import PurchaseCreate, PurchaseOut
from app.schemas.common import PaginatedResponse
from app.services.purchase_service import get_purchases, get_purchase_by_id, create_purchase
from app.services.auth_deps import require_admin

router = APIRouter(prefix="/api/purchases", tags=["Admin - Purchases"])


@router.get("", response_model=PaginatedResponse[PurchaseOut])
def list_purchases(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    supplier_id: Optional[int] = Query(None),
    status_filter: Optional[PurchaseStatus] = Query(None),
    search: Optional[str] = Query(None),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    skip = (page - 1) * page_size
    items, total = get_purchases(
        db,
        skip=skip,
        limit=page_size,
        supplier_id=supplier_id,
        status_filter=status_filter,
        search=search,
        start_date=start_date,
        end_date=end_date
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 1
    return {"items": items, "total": total, "page": page, "page_size": page_size, "total_pages": total_pages}


@router.get("/{purchase_id}", response_model=PurchaseOut)
def read_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return get_purchase_by_id(db, purchase_id)


@router.post("", response_model=PurchaseOut, status_code=status.HTTP_201_CREATED)
def record_purchase(
    purchase_in: PurchaseCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    return create_purchase(db, purchase_in, admin_user)
