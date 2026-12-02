from datetime import date, timedelta
from typing import List, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
from fastapi import HTTPException, status
from app.models.batch import Batch
from app.models.medicine import Medicine
from app.models.supplier import Supplier
from app.models.stock_movement import StockMovement, MovementType
from app.schemas.batch import BatchCreate, BatchUpdate, BatchOut, BatchFEFOSelect


def _enrich_batch_data(batch: Batch) -> BatchOut:
    today = date.today()
    delta_days = (batch.expiry_date - today).days
    return BatchOut(
        id=batch.id,
        batch_number=batch.batch_number,
        medicine_id=batch.medicine_id,
        supplier_id=batch.supplier_id,
        manufacturing_date=batch.manufacturing_date,
        expiry_date=batch.expiry_date,
        purchase_price=batch.purchase_price,
        selling_price=batch.selling_price,
        initial_quantity=batch.initial_quantity,
        available_quantity=batch.available_quantity,
        is_active=batch.is_active,
        created_at=batch.created_at,
        updated_at=batch.updated_at,
        supplier=batch.supplier,
        medicine_name=batch.medicine.name if batch.medicine else None,
        days_until_expiry=delta_days,
        is_expired=delta_days <= 0,
        is_near_expiry=0 < delta_days <= 90,
    )


def get_batches(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    medicine_id: Optional[int] = None,
    supplier_id: Optional[int] = None,
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
    status_filter: Optional[str] = None,
) -> Tuple[List[BatchOut], int]:
    today = date.today()
    query = db.query(Batch)

    if medicine_id is not None:
        query = query.filter(Batch.medicine_id == medicine_id)
    if supplier_id is not None:
        query = query.filter(Batch.supplier_id == supplier_id)
    if is_active is not None:
        query = query.filter(Batch.is_active == is_active)
    if search:
        search_fmt = f"%{search}%"
        query = query.join(Medicine, Batch.medicine_id == Medicine.id).filter(
            or_(
                Batch.batch_number.ilike(search_fmt),
                Medicine.name.ilike(search_fmt),
                Medicine.generic_name.ilike(search_fmt),
            )
        )

    if status_filter == "available":
        query = query.filter(Batch.available_quantity > 0, Batch.expiry_date > today)
    elif status_filter == "near_expiry":
        near_cutoff = today + timedelta(days=90)
        query = query.filter(Batch.available_quantity > 0, Batch.expiry_date > today, Batch.expiry_date <= near_cutoff)
    elif status_filter == "expired":
        query = query.filter(Batch.expiry_date <= today)
    elif status_filter == "out_of_stock":
        query = query.filter(Batch.available_quantity == 0)

    total = query.count()
    raw_batches = query.order_by(Batch.expiry_date.asc()).offset(skip).limit(limit).all()
    return [_enrich_batch_data(b) for b in raw_batches], total


def get_batch_by_id(db: Session, batch_id: int) -> BatchOut:
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch with ID {batch_id} not found."
        )
    return _enrich_batch_data(batch)


def get_fefo_batches_for_medicine(db: Session, medicine_id: int) -> List[BatchFEFOSelect]:
    today = date.today()
    batches = db.query(Batch).filter(
        Batch.medicine_id == medicine_id,
        Batch.available_quantity > 0,
        Batch.is_active == True,
        Batch.expiry_date > today
    ).order_by(Batch.expiry_date.asc()).all()

    return [
        BatchFEFOSelect(
            id=b.id,
            batch_number=b.batch_number,
            expiry_date=b.expiry_date,
            available_quantity=b.available_quantity,
            selling_price=b.selling_price,
            days_to_expiry=(b.expiry_date - today).days,
        )
        for b in batches
    ]


def create_batch(db: Session, batch_in: BatchCreate) -> BatchOut:
    med = db.query(Medicine).filter(Medicine.id == batch_in.medicine_id).first()
    if not med:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Medicine with ID {batch_in.medicine_id} does not exist."
        )

    existing = db.query(Batch).filter(
        Batch.medicine_id == batch_in.medicine_id,
        Batch.batch_number == batch_in.batch_number.strip()
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Batch '{batch_in.batch_number}' already exists for medicine '{med.name}'."
        )

    if batch_in.supplier_id:
        sup = db.query(Supplier).filter(Supplier.id == batch_in.supplier_id).first()
        if not sup:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Supplier with ID {batch_in.supplier_id} does not exist."
            )

    avail_qty = batch_in.available_quantity if batch_in.available_quantity is not None else batch_in.initial_quantity
    batch = Batch(
        batch_number=batch_in.batch_number.strip(),
        medicine_id=batch_in.medicine_id,
        supplier_id=batch_in.supplier_id,
        manufacturing_date=batch_in.manufacturing_date,
        expiry_date=batch_in.expiry_date,
        purchase_price=batch_in.purchase_price,
        selling_price=batch_in.selling_price,
        initial_quantity=batch_in.initial_quantity,
        available_quantity=avail_qty,
        is_active=True
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)

    db.add(
        StockMovement(
            medicine_id=batch.medicine_id,
            batch_id=batch.id,
            movement_type=MovementType.ADJUSTMENT,
            quantity=avail_qty,
            balance_after=avail_qty,
            reference_id=f"INIT-BATCH-{batch.batch_number}",
            notes="Initial batch balance creation."
        )
    )
    db.commit()
    return _enrich_batch_data(batch)


def update_batch(db: Session, batch_id: int, batch_in: BatchUpdate) -> BatchOut:
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch with ID {batch_id} not found."
        )

    if batch_in.supplier_id is not None:
        batch.supplier_id = batch_in.supplier_id
    if batch_in.manufacturing_date is not None:
        batch.manufacturing_date = batch_in.manufacturing_date
    if batch_in.expiry_date is not None:
        batch.expiry_date = batch_in.expiry_date
    if batch_in.purchase_price is not None:
        batch.purchase_price = batch_in.purchase_price
    if batch_in.selling_price is not None:
        batch.selling_price = batch_in.selling_price
    if batch_in.available_quantity is not None:
        diff = batch_in.available_quantity - batch.available_quantity
        batch.available_quantity = batch_in.available_quantity
        if diff != 0:
            db.add(
                StockMovement(
                    medicine_id=batch.medicine_id,
                    batch_id=batch.id,
                    movement_type=MovementType.ADJUSTMENT,
                    quantity=diff,
                    balance_after=batch.available_quantity,
                    notes="Manual batch quantity adjustment"
                )
            )
    if batch_in.is_active is not None:
        batch.is_active = batch_in.is_active

    db.commit()
    db.refresh(batch)
    return _enrich_batch_data(batch)
