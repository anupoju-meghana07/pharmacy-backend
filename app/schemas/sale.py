from datetime import datetime
from typing import List, Optional
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field
from app.models.sale import PaymentMethod, SaleStatus, OrderSource
from app.schemas.user import UserOut


class SaleItemCreate(BaseModel):
    medicine_id: int
    batch_id: Optional[int] = None
    quantity: int = Field(..., gt=0)
    unit_price: Optional[Decimal] = Field(default=None, ge=0)


class SaleItemOut(BaseModel):
    id: int
    sale_id: int
    medicine_id: int
    batch_id: int
    quantity: int
    unit_price: Decimal
    total_price: Decimal
    created_at: datetime
    batch_number: Optional[str] = None
    medicine_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class SaleCreate(BaseModel):
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    payment_method: PaymentMethod = PaymentMethod.CASH
    discount: Decimal = Field(default=Decimal("0.00"), ge=0)
    tax: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: Optional[str] = None
    items: List[SaleItemCreate] = Field(..., min_length=1)


class SaleOut(BaseModel):
    id: int
    invoice_number: str
    user_id: int
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    sale_date: datetime
    subtotal: Decimal
    discount: Decimal
    tax: Decimal
    shipping_fee: Decimal = Decimal("0.00")
    total_amount: Decimal
    payment_method: PaymentMethod
    payment_label: Optional[str] = None
    status: SaleStatus
    order_source: OrderSource
    coupon_code: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    user: Optional[UserOut] = None
    items: List[SaleItemOut] = []

    model_config = ConfigDict(from_attributes=True)
