from datetime import date, timedelta
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.medicine import Medicine
from app.models.batch import Batch
from app.models.stock_movement import StockMovement, MovementType


def get_inventory_summary(db: Session) -> Dict[str, Any]:
    """Calculates overall inventory valuation, quantities, and operational indicators."""
    today = date.today()
    near_expiry_cutoff = today + timedelta(days=90)

    total_medicines = db.query(Medicine).filter(Medicine.is_active == True).count()

    active_stock_stats = db.query(
        func.coalesce(func.sum(Batch.available_quantity), 0).label("total_units"),
        func.coalesce(func.sum(Batch.available_quantity * Batch.purchase_price), 0.0).label("purchase_val"),
        func.coalesce(func.sum(Batch.available_quantity * Batch.selling_price), 0.0).label("selling_val")
    ).filter(
        Batch.is_active == True,
        Batch.available_quantity > 0,
        Batch.expiry_date > today
    ).first()

    total_units = int(active_stock_stats.total_units) if active_stock_stats else 0
    purchase_val = float(active_stock_stats.purchase_val) if active_stock_stats else 0.0
    selling_val = float(active_stock_stats.selling_val) if active_stock_stats else 0.0
    potential_profit = selling_val - purchase_val

    near_expiry_count = db.query(Batch).filter(
        Batch.is_active == True,
        Batch.available_quantity > 0,
        Batch.expiry_date > today,
        Batch.expiry_date <= near_expiry_cutoff
    ).count()

    near_expiry_val = db.query(
        func.coalesce(func.sum(Batch.available_quantity * Batch.purchase_price), 0.0)
    ).filter(
        Batch.is_active == True,
        Batch.available_quantity > 0,
        Batch.expiry_date > today,
        Batch.expiry_date <= near_expiry_cutoff
    ).scalar()

    expired_count = db.query(Batch).filter(
        Batch.is_active == True,
        Batch.available_quantity > 0,
        Batch.expiry_date <= today
    ).count()

    expired_val = db.query(
        func.coalesce(func.sum(Batch.available_quantity * Batch.purchase_price), 0.0)
    ).filter(
        Batch.is_active == True,
        Batch.available_quantity > 0,
        Batch.expiry_date <= today
    ).scalar()

    all_meds = db.query(Medicine).filter(Medicine.is_active == True).all()
    low_stock_count = 0
    for m in all_meds:
        med_stock = db.query(func.coalesce(func.sum(Batch.available_quantity), 0)).filter(
            Batch.medicine_id == m.id,
            Batch.is_active == True,
            Batch.available_quantity > 0,
            Batch.expiry_date > today
        ).scalar()
        if int(med_stock or 0) <= m.reorder_threshold:
            low_stock_count += 1

    return {
        "total_medicines": total_medicines,
        "total_stock_units": total_units,
        "inventory_purchase_value": round(purchase_val, 2),
        "inventory_selling_value": round(selling_val, 2),
        "potential_profit": round(potential_profit, 2),
        "low_stock_medicines_count": low_stock_count,
        "near_expiry_batches_count": near_expiry_count,
        "near_expiry_valuation": round(float(near_expiry_val or 0.0), 2),
        "expired_batches_count": expired_count,
        "expired_inventory_loss": round(float(expired_val or 0.0), 2)
    }


def get_stock_movements(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    medicine_id: Optional[int] = None,
    batch_id: Optional[int] = None,
    movement_type: Optional[MovementType] = None,
    reference_id: Optional[str] = None
) -> Tuple[List[StockMovement], int]:
    query = db.query(StockMovement)
    if medicine_id:
        query = query.filter(StockMovement.medicine_id == medicine_id)
    if batch_id:
        query = query.filter(StockMovement.batch_id == batch_id)
    if movement_type:
        query = query.filter(StockMovement.movement_type == movement_type)
    if reference_id:
        query = query.filter(StockMovement.reference_id == reference_id)

    total = query.count()
    items = query.order_by(StockMovement.created_at.desc()).offset(skip).limit(limit).all()
    return items, total
