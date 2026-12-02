import json
from datetime import datetime, date, timedelta
from decimal import Decimal
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import or_
from fastapi import HTTPException, status
from app.models.medicine import Medicine
from app.models.category import Category
from app.models.sale import Sale, PaymentMethod, SaleStatus, OrderSource
from app.models.customer_lists import CustomerFavorite, CustomerWishlist
from app.models.user import User
from app.schemas.store import (
    StoreMedicineOut, OnlineOrderCreate, OnlineOrderOut,
    OnlineOrderItemOut, ShippingAddress
)
from app.services.medicine_service import calculate_medicine_stock_info, _parse_features
from app.services.sale_service import generate_invoice_number, allocate_and_deduct_fefo


DEFAULT_MED_IMAGE = "https://images.unsplash.com/photo-1584308666744-24d5c474f2ae?w=500"


def _to_store_medicine(db: Session, med: Medicine) -> StoreMedicineOut:
    stock_info = calculate_medicine_stock_info(db, med.id)
    price_val = stock_info["fefo_selling_price"] if stock_info["fefo_selling_price"] is not None else med.unit_price
    return StoreMedicineOut(
        id=med.id,
        name=med.name,
        generic_name=med.generic_name,
        brand=med.brand or med.manufacturer or "PharmaCare",
        category=med.category.name if med.category else "General",
        category_id=med.category_id,
        manufacturer=med.manufacturer,
        description=med.description,
        image=med.image_url or DEFAULT_MED_IMAGE,
        dosageForm=med.dosage_form or "Tablet",
        strength=med.strength or "Standard",
        price=float(price_val or 0),
        stock=int(stock_info["total_stock"]),
        currency="INR",
        rating=float(med.rating or 4.5),
        highlight=med.highlight or (med.category.name if med.category else "Verified Rx"),
        features=_parse_features(med.features_json),
        expiryDate=stock_info["nearest_expiry_date"].isoformat() if stock_info["nearest_expiry_date"] else None,
        is_in_stock=stock_info["total_stock"] > 0
    )


def get_store_medicines(
    db: Session,
    search: Optional[str] = None,
    category: Optional[str] = None
) -> List[StoreMedicineOut]:
    query = db.query(Medicine).filter(Medicine.is_active == True)
    if category and category.lower() != "all":
        query = query.join(Category, Medicine.category_id == Category.id).filter(
            Category.name.ilike(f"%{category}%")
        )
    if search:
        fmt = f"%{search}%"
        query = query.filter(
            or_(
                Medicine.name.ilike(fmt),
                Medicine.brand.ilike(fmt),
                Medicine.generic_name.ilike(fmt)
            )
        )
    meds = query.order_by(Medicine.id.asc()).all()
    return [_to_store_medicine(db, m) for m in meds]


def get_store_medicine_by_id(db: Session, medicine_id: int) -> StoreMedicineOut:
    med = db.query(Medicine).filter(Medicine.id == medicine_id, Medicine.is_active == True).first()
    if not med:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Medicine with ID {medicine_id} not found."
        )
    return _to_store_medicine(db, med)


def get_user_favorites(db: Session, user_id: int) -> List[StoreMedicineOut]:
    rows = db.query(CustomerFavorite).filter(CustomerFavorite.user_id == user_id).order_by(CustomerFavorite.created_at.desc()).all()
    return [_to_store_medicine(db, r.medicine) for r in rows if r.medicine and r.medicine.is_active]


def add_user_favorite(db: Session, user_id: int, medicine_id: int) -> List[StoreMedicineOut]:
    med = db.query(Medicine).filter(Medicine.id == medicine_id, Medicine.is_active == True).first()
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found.")
    existing = db.query(CustomerFavorite).filter(
        CustomerFavorite.user_id == user_id,
        CustomerFavorite.medicine_id == medicine_id
    ).first()
    if not existing:
        db.add(CustomerFavorite(user_id=user_id, medicine_id=medicine_id))
        db.commit()
    return get_user_favorites(db, user_id)


def remove_user_favorite(db: Session, user_id: int, medicine_id: int) -> List[StoreMedicineOut]:
    db.query(CustomerFavorite).filter(
        CustomerFavorite.user_id == user_id,
        CustomerFavorite.medicine_id == medicine_id
    ).delete(synchronize_session=False)
    db.commit()
    return get_user_favorites(db, user_id)


def get_user_wishlist(db: Session, user_id: int) -> List[StoreMedicineOut]:
    rows = db.query(CustomerWishlist).filter(CustomerWishlist.user_id == user_id).order_by(CustomerWishlist.created_at.desc()).all()
    return [_to_store_medicine(db, r.medicine) for r in rows if r.medicine and r.medicine.is_active]


def add_user_wishlist(db: Session, user_id: int, medicine_id: int) -> List[StoreMedicineOut]:
    med = db.query(Medicine).filter(Medicine.id == medicine_id, Medicine.is_active == True).first()
    if not med:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medicine not found.")
    existing = db.query(CustomerWishlist).filter(
        CustomerWishlist.user_id == user_id,
        CustomerWishlist.medicine_id == medicine_id
    ).first()
    if not existing:
        db.add(CustomerWishlist(user_id=user_id, medicine_id=medicine_id))
        db.commit()
    return get_user_wishlist(db, user_id)


def remove_user_wishlist(db: Session, user_id: int, medicine_id: int) -> List[StoreMedicineOut]:
    db.query(CustomerWishlist).filter(
        CustomerWishlist.user_id == user_id,
        CustomerWishlist.medicine_id == medicine_id
    ).delete(synchronize_session=False)
    db.commit()
    return get_user_wishlist(db, user_id)


def _map_payment_enum(method: str) -> PaymentMethod:
    cleaned = (method or "card").strip().lower()
    if "upi" in cleaned:
        return PaymentMethod.UPI
    if "cash" in cleaned or "cod" in cleaned:
        return PaymentMethod.CASH
    if "netbanking" in cleaned:
        return PaymentMethod.NETBANKING
    if "card" in cleaned:
        return PaymentMethod.CARD
    return PaymentMethod.OTHER


def _serialize_online_order(sale: Sale) -> OnlineOrderOut:
    try:
        addr_dict = json.loads(sale.shipping_address_json) if sale.shipping_address_json else {}
    except Exception:
        addr_dict = {}

    shipping_addr = ShippingAddress(
        fullName=addr_dict.get("fullName") or sale.customer_name or "Customer",
        phone=addr_dict.get("phone") or sale.customer_phone or "0000000000",
        street=addr_dict.get("street") or "Standard Delivery",
        city=addr_dict.get("city") or "Hyderabad",
        state=addr_dict.get("state") or "Telangana",
        pincode=addr_dict.get("pincode") or "500001",
    )

    # Group line items if split across batches for clean customer receipt while keeping batch details
    items_out: List[OnlineOrderItemOut] = []
    for si in sale.items:
        med = si.medicine
        items_out.append(
            OnlineOrderItemOut(
                id=si.id,
                medicine_id=si.medicine_id,
                batch_id=si.batch_id,
                batch_number=si.batch.batch_number if si.batch else None,
                name=med.name if med else f"Medicine #{si.medicine_id}",
                brand=med.brand if med else "PharmaCare",
                image=med.image_url if med and med.image_url else DEFAULT_MED_IMAGE,
                quantity=si.quantity,
                price=float(si.unit_price),
                total_price=float(si.total_price),
            )
        )

    return OnlineOrderOut(
        id=sale.id,
        orderId=sale.invoice_number,
        orderDate=sale.sale_date.strftime("%d %b %Y, %I:%M %p") if sale.sale_date else "",
        estimatedDelivery=sale.estimated_delivery or (date.today() + timedelta(days=2)).strftime("%a, %d %b %Y"),
        status="Confirmed",
        paymentMethod=sale.payment_label or sale.payment_method.value.upper(),
        couponCode=sale.coupon_code,
        subtotal=float(sale.subtotal),
        discount=float(sale.discount),
        shipping=float(sale.shipping_fee),
        totalAmount=float(sale.total_amount),
        shippingAddress=shipping_addr,
        items=items_out
    )


def place_online_order(db: Session, order_in: OnlineOrderCreate, current_user: User) -> OnlineOrderOut:
    """
    Executes an online customer storefront checkout:
    - Enforces FEFO allocation and strict expiry protection.
    - Applies server-verified PHARMA20 (20% off) coupon & ₹49 shipping fee rule.
    - Persists order in MySQL sales/sale_items and updates stock_movements & alerts.
    """
    order_code = generate_invoice_number("ORD")
    est_delivery = (date.today() + timedelta(days=2)).strftime("%a, %d %b %Y")
    pm_enum = _map_payment_enum(order_in.paymentMethod)

    try:
        sale = Sale(
            invoice_number=order_code,
            user_id=current_user.id,
            customer_name=order_in.shippingAddress.fullName.strip(),
            customer_phone=order_in.shippingAddress.phone.strip(),
            sale_date=datetime.utcnow(),
            subtotal=Decimal("0.00"),
            discount=Decimal("0.00"),
            tax=Decimal("0.00"),
            shipping_fee=Decimal("0.00"),
            total_amount=Decimal("0.00"),
            payment_method=pm_enum,
            payment_label=order_in.paymentLabel or pm_enum.value.upper(),
            status=SaleStatus.COMPLETED,
            order_source=OrderSource.ONLINE,
            coupon_code=order_in.couponCode.strip().upper() if order_in.couponCode else None,
            shipping_address_json=json.dumps(order_in.shippingAddress.model_dump()),
            estimated_delivery=est_delivery,
            notes=f"Online Order by {current_user.email}"
        )
        db.add(sale)
        db.flush()

        subtotal = Decimal("0.00")
        for item in order_in.items:
            med = db.query(Medicine).filter(Medicine.id == item.medicine_id, Medicine.is_active == True).first()
            if not med:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Medicine ID {item.medicine_id} is unavailable."
                )
            subtotal += allocate_and_deduct_fefo(
                db=db,
                sale=sale,
                med=med,
                quantity_needed=item.quantity,
                user_id=current_user.id,
                note_prefix="ONLINE ORDER"
            )

        discount = Decimal("0.00")
        if sale.coupon_code == "PHARMA20":
            discount = (subtotal * Decimal("0.20")).quantize(Decimal("0.01"))

        discounted_sub = max(Decimal("0.00"), subtotal - discount)
        shipping = Decimal("0.00") if discounted_sub > Decimal("499.00") else Decimal("49.00")
        total_amount = discounted_sub + shipping

        sale.subtotal = subtotal
        sale.discount = discount
        sale.shipping_fee = shipping
        sale.total_amount = total_amount

        db.commit()
        db.refresh(sale)
        return _serialize_online_order(sale)
    except Exception:
        db.rollback()
        raise


def get_user_orders(db: Session, user_id: int) -> List[OnlineOrderOut]:
    sales = db.query(Sale).filter(
        Sale.user_id == user_id,
        Sale.order_source == OrderSource.ONLINE
    ).order_by(Sale.sale_date.desc()).all()
    return [_serialize_online_order(s) for s in sales]


def get_user_order_by_code(db: Session, order_code: str, current_user: User, is_admin: bool = False) -> OnlineOrderOut:
    sale = db.query(Sale).filter(Sale.invoice_number == order_code).first()
    if not sale:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Order '{order_code}' not found.")
    if not is_admin and sale.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this order receipt.")
    return _serialize_online_order(sale)
