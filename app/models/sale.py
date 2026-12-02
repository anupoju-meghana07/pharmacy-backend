import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import Column, Integer, String, Text, DateTime, Numeric, ForeignKey, Enum, CheckConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class PaymentMethod(str, enum.Enum):
    CASH = "cash"
    CARD = "card"
    UPI = "upi"
    NETBANKING = "netbanking"
    OTHER = "other"


class SaleStatus(str, enum.Enum):
    COMPLETED = "completed"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"


class OrderSource(str, enum.Enum):
    POS = "pos"
    ONLINE = "online"


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    invoice_number = Column(String(50), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    customer_name = Column(String(120), nullable=True)
    customer_phone = Column(String(25), nullable=True)
    sale_date = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    subtotal = Column(Numeric(12, 2), nullable=False, default=0.00)
    discount = Column(Numeric(10, 2), nullable=False, default=0.00)
    tax = Column(Numeric(10, 2), nullable=False, default=0.00)
    shipping_fee = Column(Numeric(10, 2), nullable=False, default=0.00)
    total_amount = Column(Numeric(12, 2), nullable=False, default=0.00)
    payment_method = Column(Enum(PaymentMethod), nullable=False, default=PaymentMethod.CASH)
    payment_label = Column(String(120), nullable=True)
    status = Column(Enum(SaleStatus), nullable=False, default=SaleStatus.COMPLETED)
    order_source = Column(Enum(OrderSource), nullable=False, default=OrderSource.POS, index=True)
    coupon_code = Column(String(40), nullable=True)
    shipping_address_json = Column(Text, nullable=True)
    estimated_delivery = Column(String(80), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("subtotal >= 0", name="chk_sales_subtotal"),
        CheckConstraint("discount >= 0", name="chk_sales_discount"),
        CheckConstraint("tax >= 0", name="chk_sales_tax"),
        CheckConstraint("shipping_fee >= 0", name="chk_sales_shipping"),
        CheckConstraint("total_amount >= 0", name="chk_sales_total"),
    )

    user = relationship("User", back_populates="sales")
    items = relationship("SaleItem", back_populates="sale", cascade="all, delete-orphan")


class SaleItem(Base):
    __tablename__ = "sale_items"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sale_id = Column(Integer, ForeignKey("sales.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("batches.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    total_price = Column(Numeric(12, 2), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_si_qty"),
        CheckConstraint("unit_price >= 0", name="chk_si_unit_price"),
        CheckConstraint("total_price >= 0", name="chk_si_total_price"),
    )

    sale = relationship("Sale", back_populates="items")
    medicine = relationship("Medicine", back_populates="sale_items")
    batch = relationship("Batch", back_populates="sale_items")

    @property
    def medicine_name(self) -> Optional[str]:
        return self.medicine.name if self.medicine else None

    @property
    def batch_number(self) -> Optional[str]:
        return self.batch.batch_number if self.batch else None
