import math
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.models.alert import AlertType, AlertSeverity
from app.schemas.alert import AlertOut
from app.schemas.common import PaginatedResponse, MessageResponse
from app.services.alert_service import (
    scan_and_generate_alerts, get_alerts, resolve_alert, get_alerts_summary
)
from app.services.auth_deps import require_admin

router = APIRouter(prefix="/api/alerts", tags=["Admin - Alerts"])


@router.get("", response_model=PaginatedResponse[AlertOut])
def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    alert_type: Optional[AlertType] = Query(None),
    severity: Optional[AlertSeverity] = Query(None),
    is_resolved: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    skip = (page - 1) * page_size
    items, total = get_alerts(
        db, skip=skip, limit=page_size, alert_type=alert_type,
        severity=severity, is_resolved=is_resolved
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 1
    return {"items": items, "total": total, "page": page, "page_size": page_size, "total_pages": total_pages}


@router.get("/summary")
def read_alerts_summary(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
) -> Dict[str, Any]:
    return get_alerts_summary(db)


@router.post("/scan")
def trigger_alert_scan(
    near_expiry_days: int = Query(90, ge=1, le=365),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
) -> Dict[str, Any]:
    return scan_and_generate_alerts(db, near_expiry_days=near_expiry_days)


@router.put("/{alert_id}/resolve", response_model=MessageResponse)
def mark_alert_resolved(
    alert_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    alert = resolve_alert(db, alert_id)
    if not alert:
        return {"message": f"Alert {alert_id} not found.", "status": "error"}
    return {"message": f"Alert {alert_id} has been marked as resolved.", "status": "success"}
