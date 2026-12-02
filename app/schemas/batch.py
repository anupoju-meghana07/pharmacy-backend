from datetime import datetime, date
from typing import Optional
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.supplier import SupplierOut


class BatchBase(BaseModel):
    batch_number: str
    medicine_id: int
    supplier_id: Optional[int] = None
    manufacturing_date: Optional[date] = None
    expiry_date: date
    purchase_price: Decimal = Field(..., ge=0)
    selling_price: Decimal = Field(..., ge=0)
    initial_quantity: int = Field(..., ge=0)
    available_quantity: int = Field(..., ge=0)


class BatchCreate(BaseModel):
    batch_number: str
    medicine_id: int
    supplier_id: Optional[int] = None
    manufacturing_date: Optional[date] = None
    expiry_date: date
    purchase_price: Decimal = Field(..., ge=0)
    selling_price: Decimal = Field(..., ge=0)
    initial_quantity: int = Field(..., ge=1)
    available_quantity: Optional[int] = None


class BatchUpdate(BaseModel):
    supplier_id: Optional[int] = None
    manufacturing_date: Optional[date] = None
    expiry_date: Optional[date] = None
    purchase_price: Optional[Decimal] = Field(default=None, ge=0)
    selling_price: Optional[Decimal] = Field(default=None, ge=0)
    available_quantity: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class BatchOut(BatchBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    supplier: Optional[SupplierOut] = None
    medicine_name: Optional[str] = None
    days_until_expiry: Optional[int] = None
    is_expired: bool = False
    is_near_expiry: bool = False

    model_config = ConfigDict(from_attributes=True)


class BatchFEFOSelect(BaseModel):
    id: int
    batch_number: str
    expiry_date: date
    available_quantity: int
    selling_price: Decimal
    days_to_expiry: int

    model_config = ConfigDict(from_attributes=True)
