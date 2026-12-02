from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.store import StoreMedicineOut, OnlineOrderCreate, OnlineOrderOut
from app.services.auth_deps import get_current_user
from app.services.security import is_authorized_admin_email
from app.services.store_service import (
    get_store_medicines,
    get_store_medicine_by_id,
    get_user_favorites,
    add_user_favorite,
    remove_user_favorite,
    get_user_wishlist,
    add_user_wishlist,
    remove_user_wishlist,
    place_online_order,
    get_user_orders,
    get_user_order_by_code,
)

router = APIRouter(prefix="/api/store", tags=["Customer Storefront"])


@router.get("/medicines", response_model=List[StoreMedicineOut])
def list_store_medicines(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """Returns active medicines with live FEFO stock counts, prices, and storefront metadata."""
    return get_store_medicines(db, search=search, category=category)


@router.get("/medicines/{medicine_id}", response_model=StoreMedicineOut)
def read_store_medicine(medicine_id: int, db: Session = Depends(get_db)):
    """Returns single medicine detail for the storefront product page."""
    return get_store_medicine_by_id(db, medicine_id)


@router.get("/favorites", response_model=List[StoreMedicineOut])
def list_favorites(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_user_favorites(db, current_user.id)


@router.post("/favorites/{medicine_id}", response_model=List[StoreMedicineOut])
def add_favorite_item(
    medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return add_user_favorite(db, current_user.id, medicine_id)


@router.delete("/favorites/{medicine_id}", response_model=List[StoreMedicineOut])
def delete_favorite_item(
    medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return remove_user_favorite(db, current_user.id, medicine_id)


@router.get("/wishlist", response_model=List[StoreMedicineOut])
def list_wishlist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_user_wishlist(db, current_user.id)


@router.post("/wishlist/{medicine_id}", response_model=List[StoreMedicineOut])
def add_wishlist_item(
    medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return add_user_wishlist(db, current_user.id, medicine_id)


@router.delete("/wishlist/{medicine_id}", response_model=List[StoreMedicineOut])
def delete_wishlist_item(
    medicine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return remove_user_wishlist(db, current_user.id, medicine_id)


@router.post("/orders", response_model=OnlineOrderOut, status_code=status.HTTP_201_CREATED)
def checkout_online_order(
    order_in: OnlineOrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Places customer checkout order with FEFO inventory deduction and receipt generation."""
    return place_online_order(db, order_in, current_user)


@router.get("/orders", response_model=List[OnlineOrderOut])
def list_my_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Lists all online orders belonging to the authenticated customer."""
    return get_user_orders(db, current_user.id)


@router.get("/orders/{order_id}", response_model=OnlineOrderOut)
def read_order_receipt(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    is_admin = current_user.role == UserRole.ADMIN and is_authorized_admin_email(current_user.email)
    return get_user_order_by_code(db, order_id, current_user, is_admin=is_admin)
