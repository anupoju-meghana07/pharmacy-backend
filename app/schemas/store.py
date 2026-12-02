from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, Field


class StoreMedicineOut(BaseModel):
    id: int
    name: str
    generic_name: Optional[str] = None
    brand: Optional[str] = None
    category: str
    category_id: int
    manufacturer: Optional[str] = None
    description: Optional[str] = None
    image: Optional[str] = None
    dosageForm: Optional[str] = None
    strength: Optional[str] = None
    price: float
    stock: int
    currency: str = "INR"
    rating: float = 4.5
    highlight: Optional[str] = None
    features: List[str] = []
    expiryDate: Optional[str] = None
    is_in_stock: bool = True


class ShippingAddress(BaseModel):
    fullName: str = Field(..., min_length=2)
    phone: str = Field(..., min_length=10)
    street: str = Field(..., min_length=3)
    city: str = Field(..., min_length=2)
    state: str = Field(..., min_length=2)
    pincode: str = Field(..., min_length=5)


class OnlineOrderItemIn(BaseModel):
    medicine_id: int
    quantity: int = Field(..., gt=0)


class OnlineOrderCreate(BaseModel):
    items: List[OnlineOrderItemIn] = Field(..., min_length=1)
    shippingAddress: ShippingAddress
    paymentMethod: str = "card"
    paymentLabel: Optional[str] = None
    couponCode: Optional[str] = None


class OnlineOrderItemOut(BaseModel):
    id: int
    medicine_id: int
    batch_id: int
    batch_number: Optional[str] = None
    name: str
    brand: Optional[str] = None
    image: Optional[str] = None
    quantity: int
    price: float
    total_price: float


class OnlineOrderOut(BaseModel):
    id: int
    orderId: str
    orderDate: str
    estimatedDelivery: str
    status: str
    paymentMethod: str
    couponCode: Optional[str] = None
    subtotal: float
    discount: float
    shipping: float
    totalAmount: float
    shippingAddress: ShippingAddress
    items: List[OnlineOrderItemOut] = []
