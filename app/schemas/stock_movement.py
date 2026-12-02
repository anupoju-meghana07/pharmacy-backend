from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict
from app.models.stock_movement import MovementType
from app.schemas.user import UserOut


class StockMovementOut(BaseModel):
    id: int
    medicine_id: int
    batch_id: int
    movement_type: MovementType
    quantity: int
    balance_after: int
    reference_id: Optional[str] = None
    notes: Optional[str] = None
    user_id: Optional[int] = None
    created_at: datetime
    medicine_name: Optional[str] = None
    batch_number: Optional[str] = None
    user: Optional[UserOut] = None

    model_config = ConfigDict(from_attributes=True)
