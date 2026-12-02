import math
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.stock_movement import MovementType
from app.schemas.stock_movement import StockMovementOut
from app.schemas.common import PaginatedResponse
from app.services.inventory_service import get_inventory_summary, get_stock_movements
from app.services.auth_deps import require_admin

router = APIRouter(prefix="/api/inventory", tags=["Admin - Inventory"])


@router.get("/summary")
def read_inventory_summary(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
) -> Dict[str, Any]:
    return get_inventory_summary(db)


@router.get("/movements", response_model=PaginatedResponse[StockMovementOut])
def list_stock_movements(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    medicine_id: Optional[int] = Query(None),
    batch_id: Optional[int] = Query(None),
    movement_type: Optional[MovementType] = Query(None),
    reference_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    skip = (page - 1) * page_size
    items, total = get_stock_movements(
        db,
        skip=skip,
        limit=page_size,
        medicine_id=medicine_id,
        batch_id=batch_id,
        movement_type=movement_type,
        reference_id=reference_id
    )

    enriched = [
        StockMovementOut(
            id=item.id,
            medicine_id=item.medicine_id,
            batch_id=item.batch_id,
            movement_type=item.movement_type,
            quantity=item.quantity,
            balance_after=item.balance_after,
            reference_id=item.reference_id,
            notes=item.notes,
            user_id=item.user_id,
            created_at=item.created_at,
            medicine_name=item.medicine.name if item.medicine else None,
            batch_number=item.batch.batch_number if item.batch else None,
            user=item.user
        )
        for item in items
    ]
    total_pages = math.ceil(total / page_size) if total > 0 else 1
    return {"items": enriched, "total": total, "page": page, "page_size": page_size, "total_pages": total_pages}
