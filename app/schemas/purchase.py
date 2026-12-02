from datetime import datetime, date
from typing import List, Optional
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field
from app.models.purchase import PurchaseStatus
from app.schemas.supplier import SupplierOut
from app.schemas.user import UserOut


class PurchaseItemCreate(BaseModel):
    medicine_id: int
    batch_number: str
    manufacturing_date: Optional[date] = None
    expiry_date: date
    quantity: int = Field(..., gt=0)
    unit_cost: Decimal = Field(..., ge=0)
    selling_price: Decimal = Field(..., ge=0)


class PurchaseItemOut(BaseModel):
    id: int
    purchase_id: int
    medicine_id: int
    batch_id: int
    quantity: int
    unit_cost: Decimal
    total_cost: Decimal
    created_at: datetime
    medicine_name: Optional[str] = None
    batch_number: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class PurchaseCreate(BaseModel):
    invoice_number: str
    supplier_id: int
    purchase_date: Optional[datetime] = None
    notes: Optional[str] = None
    items: List[PurchaseItemCreate] = Field(..., min_length=1)


class VerifiedInventoryItem(BaseModel):
    medicine_id: int
    medicine_name: str
    batch_number: str
    quantity_added: int
    batch_available_quantity: int
    total_medicine_stock: int
    previous_medicine_stock: int
    is_verified: bool = True


class PurchaseOut(BaseModel):
    id: int
    invoice_number: str
    supplier_id: int
    user_id: int
    purchase_date: datetime
    total_amount: Decimal
    status: PurchaseStatus
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    supplier: Optional[SupplierOut] = None
    user: Optional[UserOut] = None
    items: List[PurchaseItemOut] = []
    verified_inventory: Optional[List[VerifiedInventoryItem]] = None

    model_config = ConfigDict(from_attributes=True)
