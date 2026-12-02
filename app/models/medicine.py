from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, DateTime, Numeric,
    ForeignKey, CheckConstraint, Index
)
from sqlalchemy.orm import relationship
from app.database import Base


class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(150), nullable=False, index=True)
    generic_name = Column(String(150), nullable=True, index=True)
    brand = Column(String(100), nullable=True)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True)
    manufacturer = Column(String(150), nullable=True)
    description = Column(Text, nullable=True)

    # Storefront presentation fields
    image_url = Column(String(500), nullable=True)
    dosage_form = Column(String(60), nullable=True)
    strength = Column(String(60), nullable=True)
    unit_price = Column(Numeric(10, 2), nullable=False, default=0.00)
    rating = Column(Numeric(3, 1), nullable=False, default=4.5)
    highlight = Column(String(80), nullable=True)
    features_json = Column(Text, nullable=True)

    reorder_threshold = Column(Integer, nullable=False, default=15)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("reorder_threshold >= 0", name="chk_medicines_threshold"),
        CheckConstraint("unit_price >= 0", name="chk_medicines_unit_price"),
        Index("idx_medicines_active_name", "is_active", "name"),
    )

    category = relationship("Category", back_populates="medicines")
    batches = relationship("Batch", back_populates="medicine")
    purchase_items = relationship("PurchaseItem", back_populates="medicine")
    sale_items = relationship("SaleItem", back_populates="medicine")
    stock_movements = relationship("StockMovement", back_populates="medicine")
    alerts = relationship("Alert", back_populates="medicine")
