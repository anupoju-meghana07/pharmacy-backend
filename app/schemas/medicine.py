from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field
from app.schemas.category import CategoryOut


class MedicineBase(BaseModel):
    name: str
    generic_name: Optional[str] = None
    brand: Optional[str] = None
    category_id: int
    manufacturer: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    dosage_form: Optional[str] = None
    strength: Optional[str] = None
    unit_price: Decimal = Field(default=Decimal("0.00"), ge=0)
    rating: Decimal = Field(default=Decimal("4.5"), ge=0, le=5)
    highlight: Optional[str] = None
    features: Optional[List[str]] = None
    reorder_threshold: int = Field(default=15, ge=0)


class MedicineCreate(MedicineBase):
    pass


class MedicineUpdate(BaseModel):
    name: Optional[str] = None
    generic_name: Optional[str] = None
    brand: Optional[str] = None
    category_id: Optional[int] = None
    manufacturer: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    dosage_form: Optional[str] = None
    strength: Optional[str] = None
    unit_price: Optional[Decimal] = Field(default=None, ge=0)
    rating: Optional[Decimal] = Field(default=None, ge=0, le=5)
    highlight: Optional[str] = None
    features: Optional[List[str]] = None
    reorder_threshold: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class MedicineOut(BaseModel):
    id: int
    name: str
    generic_name: Optional[str] = None
    brand: Optional[str] = None
    category_id: int
    manufacturer: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    dosage_form: Optional[str] = None
    strength: Optional[str] = None
    unit_price: Decimal
    rating: Decimal
    highlight: Optional[str] = None
    features: List[str] = []
    reorder_threshold: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    category: Optional[CategoryOut] = None

    model_config = ConfigDict(from_attributes=True)


class MedicineWithStock(MedicineOut):
    total_stock: int = 0
    active_batches_count: int = 0
    is_low_stock: bool = False
    selling_price: Decimal = Decimal("0.00")
    nearest_expiry_date: Optional[date] = None
