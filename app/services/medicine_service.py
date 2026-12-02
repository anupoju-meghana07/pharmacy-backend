import json
from datetime import date
from decimal import Decimal
from typing import List, Tuple, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from fastapi import HTTPException, status
from app.models.medicine import Medicine
from app.models.category import Category
from app.models.batch import Batch
from app.models.sale import SaleItem
from app.models.purchase import PurchaseItem
from app.schemas.medicine import MedicineCreate, MedicineUpdate, MedicineWithStock


def _parse_features(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return [s.strip() for s in raw.split(",") if s.strip()]


def calculate_medicine_stock_info(db: Session, medicine_id: int) -> Dict[str, Any]:
    """Calculates active non-expired stock, active batch count, and FEFO batch selling price/expiry."""
    today = date.today()
    active_batches = db.query(Batch).filter(
        Batch.medicine_id == medicine_id,
        Batch.is_active == True,
        Batch.available_quantity > 0,
        Batch.expiry_date > today
    ).order_by(Batch.expiry_date.asc()).all()

    total_stock = sum(b.available_quantity for b in active_batches)
    batch_count = len(active_batches)
    nearest_expiry = active_batches[0].expiry_date if active_batches else None
    fefo_price = active_batches[0].selling_price if active_batches else None

    return {
        "total_stock": total_stock,
        "active_batches_count": batch_count,
        "nearest_expiry_date": nearest_expiry,
        "fefo_selling_price": fefo_price,
    }


def _to_medicine_with_stock(db: Session, med: Medicine) -> MedicineWithStock:
    stock_info = calculate_medicine_stock_info(db, med.id)
    is_low = stock_info["total_stock"] <= med.reorder_threshold
    selling_price = stock_info["fefo_selling_price"] if stock_info["fefo_selling_price"] is not None else med.unit_price
    return MedicineWithStock(
        id=med.id,
        name=med.name,
        generic_name=med.generic_name,
        brand=med.brand,
        category_id=med.category_id,
        manufacturer=med.manufacturer,
        description=med.description,
        image_url=med.image_url,
        dosage_form=med.dosage_form,
        strength=med.strength,
        unit_price=med.unit_price,
        rating=med.rating,
        highlight=med.highlight,
        features=_parse_features(med.features_json),
        reorder_threshold=med.reorder_threshold,
        is_active=med.is_active,
        created_at=med.created_at,
        updated_at=med.updated_at,
        category=med.category,
        total_stock=stock_info["total_stock"],
        active_batches_count=stock_info["active_batches_count"],
        is_low_stock=is_low,
        selling_price=Decimal(str(selling_price or 0)),
        nearest_expiry_date=stock_info["nearest_expiry_date"],
    )


def get_medicines(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    category_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    is_low_stock: Optional[bool] = None,
) -> Tuple[List[MedicineWithStock], int]:
    query = db.query(Medicine)
    if is_active is not None:
        query = query.filter(Medicine.is_active == is_active)
    if category_id is not None:
        query = query.filter(Medicine.category_id == category_id)
    if search:
        search_fmt = f"%{search}%"
        query = query.filter(
            or_(
                Medicine.name.ilike(search_fmt),
                Medicine.generic_name.ilike(search_fmt),
                Medicine.brand.ilike(search_fmt),
                Medicine.manufacturer.ilike(search_fmt),
            )
        )

    all_matching = query.order_by(Medicine.name.asc()).all()
    results: List[MedicineWithStock] = []

    for med in all_matching:
        dto = _to_medicine_with_stock(db, med)
        if is_low_stock is not None and dto.is_low_stock != is_low_stock:
            continue
        results.append(dto)

    total = len(results)
    return results[skip : skip + limit], total


def get_medicine_by_id(db: Session, medicine_id: int) -> MedicineWithStock:
    med = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not med:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicine with ID {medicine_id} not found."
        )
    return _to_medicine_with_stock(db, med)


def create_medicine(db: Session, medicine_in: MedicineCreate) -> Medicine:
    cat = db.query(Category).filter(Category.id == medicine_in.category_id, Category.is_active == True).first()
    if not cat:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category with ID {medicine_in.category_id} does not exist or is inactive."
        )

    existing = db.query(Medicine).filter(Medicine.name.ilike(medicine_in.name.strip())).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Medicine '{medicine_in.name}' already exists."
        )

    medicine = Medicine(
        name=medicine_in.name.strip(),
        generic_name=medicine_in.generic_name.strip() if medicine_in.generic_name else None,
        brand=medicine_in.brand.strip() if medicine_in.brand else None,
        category_id=medicine_in.category_id,
        manufacturer=medicine_in.manufacturer.strip() if medicine_in.manufacturer else None,
        description=medicine_in.description.strip() if medicine_in.description else None,
        image_url=medicine_in.image_url.strip() if medicine_in.image_url else None,
        dosage_form=medicine_in.dosage_form.strip() if medicine_in.dosage_form else None,
        strength=medicine_in.strength.strip() if medicine_in.strength else None,
        unit_price=medicine_in.unit_price,
        rating=medicine_in.rating,
        highlight=medicine_in.highlight.strip() if medicine_in.highlight else None,
        features_json=json.dumps(medicine_in.features) if medicine_in.features is not None else None,
        reorder_threshold=medicine_in.reorder_threshold,
        is_active=True
    )
    db.add(medicine)
    db.commit()
    db.refresh(medicine)
    return medicine


def update_medicine(db: Session, medicine_id: int, medicine_in: MedicineUpdate) -> Medicine:
    med = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not med:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicine with ID {medicine_id} not found."
        )

    if medicine_in.category_id is not None and medicine_in.category_id != med.category_id:
        cat = db.query(Category).filter(Category.id == medicine_in.category_id, Category.is_active == True).first()
        if not cat:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Category with ID {medicine_in.category_id} does not exist or is inactive."
            )
        med.category_id = medicine_in.category_id

    for field in ["name", "generic_name", "brand", "manufacturer", "description", "image_url", "dosage_form", "strength", "highlight"]:
        val = getattr(medicine_in, field)
        if val is not None:
            setattr(med, field, val.strip() if val else None)

    if medicine_in.unit_price is not None:
        med.unit_price = medicine_in.unit_price
    if medicine_in.rating is not None:
        med.rating = medicine_in.rating
    if medicine_in.features is not None:
        med.features_json = json.dumps(medicine_in.features)
    if medicine_in.reorder_threshold is not None:
        med.reorder_threshold = medicine_in.reorder_threshold
    if medicine_in.is_active is not None:
        med.is_active = medicine_in.is_active

    db.commit()
    db.refresh(med)
    return med


def delete_or_deactivate_medicine(db: Session, medicine_id: int) -> bool:
    med = db.query(Medicine).filter(Medicine.id == medicine_id).first()
    if not med:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicine with ID {medicine_id} not found."
        )

    has_batches = db.query(Batch).filter(Batch.medicine_id == medicine_id).count()
    has_sales = db.query(SaleItem).filter(SaleItem.medicine_id == medicine_id).count()
    has_purchases = db.query(PurchaseItem).filter(PurchaseItem.medicine_id == medicine_id).count()

    if has_batches > 0 or has_sales > 0 or has_purchases > 0:
        med.is_active = False
        db.commit()
        return False
    db.delete(med)
    db.commit()
    return True
