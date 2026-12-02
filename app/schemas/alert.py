from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict
from app.models.alert import AlertType, AlertSeverity


class AlertBase(BaseModel):
    alert_type: AlertType
    severity: AlertSeverity = AlertSeverity.WARNING
    medicine_id: int
    batch_id: Optional[int] = None
    message: str


class AlertOut(AlertBase):
    id: int
    is_resolved: bool
    resolved_at: Optional[datetime] = None
    created_at: datetime
    medicine_name: Optional[str] = None
    batch_number: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
