import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import Column, Integer, String, Text, DateTime, Numeric, ForeignKey, Enum, CheckConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class PurchaseStatus(str, enum.Enum):
    RECEIVED = "received"
    CANCELLED = "cancelled"
    PENDING = "pending"


class Purchase(Base):
    __tablename__ = "purchases"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    invoice_number = Column(String(50), unique=True, nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    purchase_date = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    total_amount = Column(Numeric(12, 2), nullable=False, default=0.00)
    status = Column(Enum(PurchaseStatus), nullable=False, default=PurchaseStatus.RECEIVED)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("total_amount >= 0", name="chk_purchases_total"),
    )

    supplier = relationship("Supplier", back_populates="purchases")
    user = relationship("User", back_populates="purchases")
    items = relationship("PurchaseItem", back_populates="purchase", cascade="all, delete-orphan")


class PurchaseItem(Base):
    __tablename__ = "purchase_items"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    purchase_id = Column(Integer, ForeignKey("purchases.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("batches.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    unit_cost = Column(Numeric(10, 2), nullable=False)
    total_cost = Column(Numeric(12, 2), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_pi_qty"),
        CheckConstraint("unit_cost >= 0", name="chk_pi_unit_cost"),
        CheckConstraint("total_cost >= 0", name="chk_pi_total_cost"),
    )

    purchase = relationship("Purchase", back_populates="items")
    medicine = relationship("Medicine", back_populates="purchase_items")
    batch = relationship("Batch", back_populates="purchase_items")

    @property
    def medicine_name(self) -> Optional[str]:
        return self.medicine.name if self.medicine else None

    @property
    def batch_number(self) -> Optional[str]:
        return self.batch.batch_number if self.batch else None
