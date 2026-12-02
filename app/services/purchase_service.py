from datetime import datetime
from decimal import Decimal
from typing import List, Tuple, Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from fastapi import HTTPException, status
from app.models.purchase import Purchase, PurchaseItem, PurchaseStatus
from app.models.batch import Batch
from app.models.medicine import Medicine
from app.models.supplier import Supplier
from app.models.stock_movement import StockMovement, MovementType
from app.models.user import User
from app.schemas.purchase import PurchaseCreate, VerifiedInventoryItem


def get_purchases(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    supplier_id: Optional[int] = None,
    status_filter: Optional[PurchaseStatus] = None,
    search: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> Tuple[List[Purchase], int]:
    query = db.query(Purchase)
    if supplier_id is not None:
        query = query.filter(Purchase.supplier_id == supplier_id)
    if status_filter is not None:
        query = query.filter(Purchase.status == status_filter)
    if search:
        search_fmt = f"%{search}%"
        query = query.join(Supplier, Purchase.supplier_id == Supplier.id).filter(
            or_(Purchase.invoice_number.ilike(search_fmt), Supplier.name.ilike(search_fmt))
        )
    if start_date:
        query = query.filter(Purchase.purchase_date >= start_date)
    if end_date:
        query = query.filter(Purchase.purchase_date <= end_date)

    total = query.count()
    items = query.order_by(Purchase.purchase_date.desc()).offset(skip).limit(limit).all()
    return items, total


def get_purchase_by_id(db: Session, purchase_id: int) -> Purchase:
    purchase = db.query(Purchase).filter(Purchase.id == purchase_id).first()
    if not purchase:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Purchase record with ID {purchase_id} not found."
        )
    return purchase


def create_purchase(db: Session, purchase_in: PurchaseCreate, current_user: User) -> Purchase:
    supplier = db.query(Supplier).filter(Supplier.id == purchase_in.supplier_id, Supplier.is_active == True).first()
    if not supplier:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Supplier with ID {purchase_in.supplier_id} not found or inactive."
        )

    clean_invoice = purchase_in.invoice_number.strip()
    if db.query(Purchase).filter(Purchase.invoice_number == clean_invoice).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Purchase invoice '{clean_invoice}' already exists in records."
        )

    seen_batches = set()
    for item_in in purchase_in.items:
        batch_key = (item_in.medicine_id, item_in.batch_number.strip().upper())
        if batch_key in seen_batches:
            med = db.query(Medicine).filter(Medicine.id == item_in.medicine_id).first()
            med_name = med.name if med else f"Medicine ID {item_in.medicine_id}"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Duplicate batch detected in purchase order: '{batch_key[1]}' for '{med_name}'."
            )
        seen_batches.add(batch_key)

    distinct_med_ids = list({item.medicine_id for item in purchase_in.items})
    pre_stock_map: Dict[int, int] = {}
    med_objects: Dict[int, Medicine] = {}

    for med_id in distinct_med_ids:
        med = db.query(Medicine).filter(Medicine.id == med_id).first()
        if not med:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Medicine ID {med_id} not found.")
        med_objects[med_id] = med
        pre_stock_map[med_id] = int(
            db.query(func.coalesce(func.sum(Batch.available_quantity), 0)).filter(
                Batch.medicine_id == med_id, Batch.is_active == True
            ).scalar() or 0
        )

    try:
        total_purchase_amount = Decimal("0.00")
        touched_batches: List[Batch] = []
        quantity_added_per_medicine: Dict[int, int] = {m_id: 0 for m_id in distinct_med_ids}

        purchase = Purchase(
            invoice_number=clean_invoice,
            supplier_id=purchase_in.supplier_id,
            user_id=current_user.id,
            purchase_date=purchase_in.purchase_date or datetime.utcnow(),
            total_amount=Decimal("0.00"),
            status=PurchaseStatus.RECEIVED,
            notes=purchase_in.notes
        )
        db.add(purchase)
        db.flush()

        for item_in in purchase_in.items:
            clean_batch_num = item_in.batch_number.strip().upper()
            med = med_objects[item_in.medicine_id]

            existing_batch = db.query(Batch).filter(
                Batch.medicine_id == item_in.medicine_id,
                Batch.batch_number == clean_batch_num
            ).first()

            if existing_batch:
                if existing_batch.expiry_date != item_in.expiry_date:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Batch conflict for '{med.name}': Batch '{clean_batch_num}' already exists "
                            f"with expiry {existing_batch.expiry_date}, cannot set {item_in.expiry_date}."
                        )
                    )
                existing_batch.available_quantity += item_in.quantity
                existing_batch.initial_quantity += item_in.quantity
                existing_batch.purchase_price = item_in.unit_cost
                existing_batch.selling_price = item_in.selling_price
                existing_batch.is_active = True
                if item_in.manufacturing_date:
                    existing_batch.manufacturing_date = item_in.manufacturing_date
                batch = existing_batch
            else:
                batch = Batch(
                    batch_number=clean_batch_num,
                    medicine_id=item_in.medicine_id,
                    supplier_id=purchase_in.supplier_id,
                    manufacturing_date=item_in.manufacturing_date,
                    expiry_date=item_in.expiry_date,
                    purchase_price=item_in.unit_cost,
                    selling_price=item_in.selling_price,
                    initial_quantity=item_in.quantity,
                    available_quantity=item_in.quantity,
                    is_active=True
                )
                db.add(batch)

            db.flush()
            touched_batches.append(batch)
            quantity_added_per_medicine[item_in.medicine_id] += item_in.quantity

            line_cost = Decimal(str(item_in.quantity)) * Decimal(str(item_in.unit_cost))
            total_purchase_amount += line_cost

            db.add(
                PurchaseItem(
                    purchase_id=purchase.id,
                    medicine_id=item_in.medicine_id,
                    batch_id=batch.id,
                    quantity=item_in.quantity,
                    unit_cost=item_in.unit_cost,
                    total_cost=line_cost
                )
            )
            db.add(
                StockMovement(
                    medicine_id=item_in.medicine_id,
                    batch_id=batch.id,
                    movement_type=MovementType.PURCHASE,
                    quantity=item_in.quantity,
                    balance_after=batch.available_quantity,
                    reference_id=purchase.invoice_number,
                    notes=f"Purchase Order {clean_invoice} from {supplier.name}",
                    user_id=current_user.id
                )
            )

        purchase.total_amount = total_purchase_amount
        db.flush()

        verified_inventory_summary: List[VerifiedInventoryItem] = []
        for med_id in distinct_med_ids:
            med = med_objects[med_id]
            expected = pre_stock_map[med_id] + quantity_added_per_medicine[med_id]
            actual = int(
                db.query(func.coalesce(func.sum(Batch.available_quantity), 0)).filter(
                    Batch.medicine_id == med_id, Batch.is_active == True
                ).scalar() or 0
            )
            if actual != expected:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Inventory verification mismatch for '{med.name}': expected {expected}, actual {actual}."
                )

        for item_in in purchase_in.items:
            med = med_objects[item_in.medicine_id]
            batch_rec = next(
                b for b in touched_batches
                if b.medicine_id == item_in.medicine_id and b.batch_number == item_in.batch_number.strip().upper()
            )
            total_med_stock = int(
                db.query(func.coalesce(func.sum(Batch.available_quantity), 0)).filter(
                    Batch.medicine_id == item_in.medicine_id, Batch.is_active == True
                ).scalar() or 0
            )
            verified_inventory_summary.append(
                VerifiedInventoryItem(
                    medicine_id=med.id,
                    medicine_name=med.name,
                    batch_number=batch_rec.batch_number,
                    quantity_added=item_in.quantity,
                    batch_available_quantity=batch_rec.available_quantity,
                    total_medicine_stock=total_med_stock,
                    previous_medicine_stock=pre_stock_map[med.id],
                    is_verified=True
                )
            )

        db.commit()
        db.refresh(purchase)
        purchase.verified_inventory = verified_inventory_summary
        return purchase

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database transaction failure during purchase intake: {str(e)}"
        )
