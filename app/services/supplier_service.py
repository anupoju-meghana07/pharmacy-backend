from typing import List, Tuple, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from fastapi import HTTPException, status
from app.models.supplier import Supplier
from app.models.purchase import Purchase
from app.models.batch import Batch
from app.schemas.supplier import SupplierCreate, SupplierUpdate


def get_suppliers(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
) -> Tuple[List[Supplier], int]:
    query = db.query(Supplier)
    if is_active is not None:
        query = query.filter(Supplier.is_active == is_active)
    if search:
        search_fmt = f"%{search}%"
        query = query.filter(
            or_(
                Supplier.name.ilike(search_fmt),
                Supplier.contact_person.ilike(search_fmt),
                Supplier.phone.ilike(search_fmt),
                Supplier.email.ilike(search_fmt),
            )
        )
    total = query.count()
    items = query.order_by(Supplier.name.asc()).offset(skip).limit(limit).all()
    return items, total


def get_supplier_by_id(db: Session, supplier_id: int) -> Supplier:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier with ID {supplier_id} not found."
        )
    return supplier


def create_supplier(db: Session, supplier_in: SupplierCreate) -> Supplier:
    supplier = Supplier(
        name=supplier_in.name.strip(),
        contact_person=supplier_in.contact_person.strip() if supplier_in.contact_person else None,
        email=supplier_in.email.strip() if supplier_in.email else None,
        phone=supplier_in.phone.strip(),
        address=supplier_in.address.strip() if supplier_in.address else None,
        is_active=True
    )
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


def update_supplier(db: Session, supplier_id: int, supplier_in: SupplierUpdate) -> Supplier:
    supplier = get_supplier_by_id(db, supplier_id)
    if supplier_in.name is not None:
        supplier.name = supplier_in.name.strip()
    if supplier_in.contact_person is not None:
        supplier.contact_person = supplier_in.contact_person.strip() if supplier_in.contact_person else None
    if supplier_in.email is not None:
        supplier.email = supplier_in.email.strip() if supplier_in.email else None
    if supplier_in.phone is not None:
        supplier.phone = supplier_in.phone.strip()
    if supplier_in.address is not None:
        supplier.address = supplier_in.address.strip() if supplier_in.address else None
    if supplier_in.is_active is not None:
        supplier.is_active = supplier_in.is_active

    db.commit()
    db.refresh(supplier)
    return supplier


def delete_or_deactivate_supplier(db: Session, supplier_id: int) -> bool:
    supplier = get_supplier_by_id(db, supplier_id)
    has_purchases = db.query(Purchase).filter(Purchase.supplier_id == supplier_id).count()
    has_batches = db.query(Batch).filter(Batch.supplier_id == supplier_id).count()
    if has_purchases > 0 or has_batches > 0:
        supplier.is_active = False
        db.commit()
        return False
    db.delete(supplier)
    db.commit()
    return True


def get_supplier_performance(db: Session, supplier_id: int) -> Dict[str, Any]:
    supplier = get_supplier_by_id(db, supplier_id)
    total_purchases = db.query(Purchase).filter(Purchase.supplier_id == supplier_id).count()
    total_spend = db.query(func.coalesce(func.sum(Purchase.total_amount), 0.0)).filter(
        Purchase.supplier_id == supplier_id
    ).scalar()
    total_batches = db.query(Batch).filter(Batch.supplier_id == supplier_id).count()
    active_batches = db.query(Batch).filter(
        Batch.supplier_id == supplier_id,
        Batch.available_quantity > 0,
        Batch.is_active == True
    ).count()

    return {
        "supplier_id": supplier.id,
        "supplier_name": supplier.name,
        "contact_person": supplier.contact_person,
        "phone": supplier.phone,
        "email": supplier.email,
        "total_invoices": total_purchases,
        "total_spend": float(total_spend),
        "total_supplied_batches": total_batches,
        "active_stock_batches": active_batches
    }
