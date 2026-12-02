import uuid
from datetime import datetime, date
from decimal import Decimal
from typing import List, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from fastapi import HTTPException, status
from app.models.sale import Sale, SaleItem, PaymentMethod, SaleStatus, OrderSource
from app.models.batch import Batch
from app.models.medicine import Medicine
from app.models.stock_movement import StockMovement, MovementType
from app.models.alert import Alert, AlertType, AlertSeverity
from app.models.user import User
from app.schemas.sale import SaleCreate


def generate_invoice_number(prefix: str = "INV") -> str:
    """Generates unique invoice sequence."""
    now_str = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    rand_suffix = uuid.uuid4().hex[:4].upper()
    return f"{prefix}-{now_str}-{rand_suffix}"


def _evaluate_post_sale_low_stock(db: Session, med: Medicine, today: date) -> None:
    """Checks remaining non-expired stock after deduction and updates/creates active low-stock alert."""
    remaining = db.query(func.coalesce(func.sum(Batch.available_quantity), 0)).filter(
        Batch.medicine_id == med.id,
        Batch.is_active == True,
        Batch.available_quantity > 0,
        Batch.expiry_date > today
    ).scalar()
    avail_qty = int(remaining or 0)

    if avail_qty <= med.reorder_threshold:
        target_type = AlertType.OUT_OF_STOCK if avail_qty == 0 else AlertType.LOW_STOCK
        target_sev = AlertSeverity.CRITICAL if avail_qty == 0 else AlertSeverity.WARNING
        target_msg = (
            f"CRITICAL: '{med.name}' is completely OUT OF STOCK! Immediate reorder required."
            if avail_qty == 0
            else f"Stock low for '{med.name}': {avail_qty} remaining (Reorder threshold: {med.reorder_threshold})."
        )

        existing = db.query(Alert).filter(
            Alert.medicine_id == med.id,
            Alert.alert_type.in_([AlertType.LOW_STOCK, AlertType.OUT_OF_STOCK]),
            Alert.is_resolved == False
        ).first()

        if existing:
            existing.alert_type = target_type
            existing.severity = target_sev
            existing.message = target_msg
        else:
            db.add(
                Alert(
                    alert_type=target_type,
                    severity=target_sev,
                    medicine_id=med.id,
                    message=target_msg,
                    is_resolved=False
                )
            )


def allocate_and_deduct_fefo(
    db: Session,
    sale: Sale,
    med: Medicine,
    quantity_needed: int,
    user_id: int,
    batch_id: Optional[int] = None,
    override_unit_price: Optional[Decimal] = None,
    note_prefix: str = "POS",
) -> Decimal:
    """
    Shared atomic FEFO stock allocation helper used by both Admin POS and Online Customer Checkout.
    Locks batch rows via with_for_update(), enforces strict expiry blocks, and audits stock movements.
    """
    today = date.today()
    line_subtotal = Decimal("0.00")

    if batch_id:
        batch = db.query(Batch).with_for_update().filter(
            Batch.id == batch_id,
            Batch.medicine_id == med.id,
            Batch.is_active == True
        ).first()
        if not batch:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Selected batch ID {batch_id} not found for '{med.name}'."
            )
        if batch.expiry_date <= today:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot dispense '{med.name}' from batch '{batch.batch_number}': expired on {batch.expiry_date}."
            )
        if batch.available_quantity < quantity_needed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient stock in batch '{batch.batch_number}'. Requested {quantity_needed}, available {batch.available_quantity}."
            )

        batch.available_quantity -= quantity_needed
        unit_price = override_unit_price if override_unit_price is not None else (batch.selling_price or med.unit_price)
        line_total = Decimal(str(quantity_needed)) * Decimal(str(unit_price))
        line_subtotal += line_total

        db.add(
            SaleItem(
                sale_id=sale.id,
                medicine_id=med.id,
                batch_id=batch.id,
                quantity=quantity_needed,
                unit_price=unit_price,
                total_price=line_total
            )
        )
        db.add(
            StockMovement(
                medicine_id=med.id,
                batch_id=batch.id,
                movement_type=MovementType.SALE,
                quantity=-quantity_needed,
                balance_after=batch.available_quantity,
                reference_id=sale.invoice_number,
                notes=f"{note_prefix}: Dispensed to {sale.customer_name}",
                user_id=user_id
            )
        )
    else:
        fefo_batches = db.query(Batch).with_for_update().filter(
            Batch.medicine_id == med.id,
            Batch.is_active == True,
            Batch.available_quantity > 0,
            Batch.expiry_date > today
        ).order_by(Batch.expiry_date.asc()).all()

        total_avail = sum(b.available_quantity for b in fefo_batches)
        if total_avail < quantity_needed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient non-expired stock for '{med.name}'. Required: {quantity_needed}, Available: {total_avail}."
            )

        remaining_to_fill = quantity_needed
        for b in fefo_batches:
            if remaining_to_fill <= 0:
                break
            allocated = min(b.available_quantity, remaining_to_fill)
            b.available_quantity -= allocated
            remaining_to_fill -= allocated

            unit_price = override_unit_price if override_unit_price is not None else (b.selling_price or med.unit_price)
            line_total = Decimal(str(allocated)) * Decimal(str(unit_price))
            line_subtotal += line_total

            db.add(
                SaleItem(
                    sale_id=sale.id,
                    medicine_id=med.id,
                    batch_id=b.id,
                    quantity=allocated,
                    unit_price=unit_price,
                    total_price=line_total
                )
            )
            db.add(
                StockMovement(
                    medicine_id=med.id,
                    batch_id=b.id,
                    movement_type=MovementType.SALE,
                    quantity=-allocated,
                    balance_after=b.available_quantity,
                    reference_id=sale.invoice_number,
                    notes=f"{note_prefix}: FEFO dispensed from batch {b.batch_number}",
                    user_id=user_id
                )
            )

    db.flush()
    _evaluate_post_sale_low_stock(db, med, today)
    return line_subtotal


def get_sales(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    payment_method: Optional[PaymentMethod] = None,
    status_filter: Optional[SaleStatus] = None,
    order_source: Optional[OrderSource] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> Tuple[List[Sale], int]:
    query = db.query(Sale)
    if payment_method:
        query = query.filter(Sale.payment_method == payment_method)
    if status_filter:
        query = query.filter(Sale.status == status_filter)
    if order_source:
        query = query.filter(Sale.order_source == order_source)
    if search:
        search_fmt = f"%{search}%"
        query = query.filter(
            or_(
                Sale.invoice_number.ilike(search_fmt),
                Sale.customer_name.ilike(search_fmt),
                Sale.customer_phone.ilike(search_fmt)
            )
        )
    if start_date:
        query = query.filter(Sale.sale_date >= start_date)
    if end_date:
        query = query.filter(Sale.sale_date <= end_date)

    total = query.count()
    items = query.order_by(Sale.sale_date.desc()).offset(skip).limit(limit).all()
    return items, total


def get_sale_by_id(db: Session, sale_id: int) -> Sale:
    sale = db.query(Sale).filter(Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sale transaction with ID {sale_id} not found."
        )
    return sale


def process_sale_transaction(db: Session, sale_in: SaleCreate, current_user: User) -> Sale:
    """Executes strict FEFO Admin POS checkout transaction."""
    invoice_num = generate_invoice_number("INV")
    try:
        subtotal = Decimal("0.00")
        sale = Sale(
            invoice_number=invoice_num,
            user_id=current_user.id,
            customer_name=sale_in.customer_name.strip() if sale_in.customer_name else "Walk-in Customer",
            customer_phone=sale_in.customer_phone.strip() if sale_in.customer_phone else None,
            sale_date=datetime.utcnow(),
            subtotal=Decimal("0.00"),
            discount=sale_in.discount,
            tax=sale_in.tax,
            shipping_fee=Decimal("0.00"),
            total_amount=Decimal("0.00"),
            payment_method=sale_in.payment_method,
            payment_label=sale_in.payment_method.value.upper(),
            status=SaleStatus.COMPLETED,
            order_source=OrderSource.POS,
            notes=sale_in.notes
        )
        db.add(sale)
        db.flush()

        for item_req in sale_in.items:
            med = db.query(Medicine).filter(Medicine.id == item_req.medicine_id, Medicine.is_active == True).first()
            if not med:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Medicine ID {item_req.medicine_id} not found or is inactive."
                )
            subtotal += allocate_and_deduct_fefo(
                db=db,
                sale=sale,
                med=med,
                quantity_needed=item_req.quantity,
                user_id=current_user.id,
                batch_id=item_req.batch_id,
                override_unit_price=item_req.unit_price,
                note_prefix="POS"
            )

        sale.subtotal = subtotal
        sale.total_amount = max(Decimal("0.00"), subtotal + sale.tax - sale.discount)

        db.commit()
        db.refresh(sale)
        return sale
    except Exception:
        db.rollback()
        raise
