from datetime import date, datetime, timedelta
from typing import List, Tuple, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.alert import Alert, AlertType, AlertSeverity
from app.models.medicine import Medicine
from app.models.batch import Batch
from app.schemas.alert import AlertOut


def scan_and_generate_alerts(db: Session, near_expiry_days: int = 90) -> Dict[str, Any]:
    today = date.today()
    near_cutoff = today + timedelta(days=near_expiry_days)
    new_alerts_count = 0
    auto_resolved_count = 0

    medicines = db.query(Medicine).filter(Medicine.is_active == True).all()
    for med in medicines:
        avail_stock = db.query(func.coalesce(func.sum(Batch.available_quantity), 0)).filter(
            Batch.medicine_id == med.id,
            Batch.is_active == True,
            Batch.available_quantity > 0,
            Batch.expiry_date > today
        ).scalar()
        avail_stock_int = int(avail_stock or 0)

        existing_stock_alert = db.query(Alert).filter(
            Alert.medicine_id == med.id,
            Alert.alert_type.in_([AlertType.LOW_STOCK, AlertType.OUT_OF_STOCK]),
            Alert.is_resolved == False
        ).first()

        if avail_stock_int <= med.reorder_threshold:
            target_type = AlertType.OUT_OF_STOCK if avail_stock_int == 0 else AlertType.LOW_STOCK
            target_severity = AlertSeverity.CRITICAL if avail_stock_int == 0 else AlertSeverity.WARNING
            target_msg = (
                f"CRITICAL: '{med.name}' is completely OUT OF STOCK! Immediate reorder required."
                if avail_stock_int == 0
                else f"Low Stock Warning for '{med.name}': {avail_stock_int} units remaining (Reorder threshold: {med.reorder_threshold})."
            )
            if existing_stock_alert:
                existing_stock_alert.alert_type = target_type
                existing_stock_alert.severity = target_severity
                existing_stock_alert.message = target_msg
            else:
                db.add(
                    Alert(
                        alert_type=target_type,
                        severity=target_severity,
                        medicine_id=med.id,
                        message=target_msg,
                        is_resolved=False
                    )
                )
                new_alerts_count += 1
        elif existing_stock_alert:
            existing_stock_alert.is_resolved = True
            existing_stock_alert.resolved_at = datetime.utcnow()
            auto_resolved_count += 1

    expired_batches = db.query(Batch).filter(
        Batch.is_active == True,
        Batch.available_quantity > 0,
        Batch.expiry_date <= today
    ).all()

    for eb in expired_batches:
        existing_batch_alert = db.query(Alert).filter(
            Alert.batch_id == eb.id,
            Alert.is_resolved == False
        ).first()
        med_name = eb.medicine.name if eb.medicine else f"Medicine ID {eb.medicine_id}"
        msg = f"CRITICAL: Batch '{eb.batch_number}' for '{med_name}' expired on {eb.expiry_date}! Quarantine {eb.available_quantity} units immediately."
        if existing_batch_alert:
            existing_batch_alert.alert_type = AlertType.EXPIRED
            existing_batch_alert.severity = AlertSeverity.CRITICAL
            existing_batch_alert.message = msg
        else:
            db.add(
                Alert(
                    alert_type=AlertType.EXPIRED,
                    severity=AlertSeverity.CRITICAL,
                    medicine_id=eb.medicine_id,
                    batch_id=eb.id,
                    message=msg,
                    is_resolved=False
                )
            )
            new_alerts_count += 1

    near_batches = db.query(Batch).filter(
        Batch.is_active == True,
        Batch.available_quantity > 0,
        Batch.expiry_date > today,
        Batch.expiry_date <= near_cutoff
    ).all()

    for nb in near_batches:
        days_left = (nb.expiry_date - today).days
        existing_batch_alert = db.query(Alert).filter(
            Alert.batch_id == nb.id,
            Alert.is_resolved == False
        ).first()
        severity = AlertSeverity.CRITICAL if days_left <= 30 else AlertSeverity.WARNING
        med_name = nb.medicine.name if nb.medicine else f"Medicine ID {nb.medicine_id}"
        msg = f"Batch '{nb.batch_number}' for '{med_name}' expires in {days_left} days (Date: {nb.expiry_date}, Available: {nb.available_quantity})."
        if existing_batch_alert:
            existing_batch_alert.severity = severity
            existing_batch_alert.message = msg
        else:
            db.add(
                Alert(
                    alert_type=AlertType.NEAR_EXPIRY,
                    severity=severity,
                    medicine_id=nb.medicine_id,
                    batch_id=nb.id,
                    message=msg,
                    is_resolved=False
                )
            )
            new_alerts_count += 1

    depleted_batch_alerts = db.query(Alert).join(Batch, Alert.batch_id == Batch.id).filter(
        Alert.is_resolved == False,
        (Batch.available_quantity <= 0) | (Batch.is_active == False)
    ).all()

    for dba in depleted_batch_alerts:
        dba.is_resolved = True
        dba.resolved_at = datetime.utcnow()
        auto_resolved_count += 1

    db.commit()

    summary = get_alerts_summary(db)
    summary.update({
        "status": "success",
        "new_alerts_registered": new_alerts_count,
        "auto_resolved_count": auto_resolved_count,
        "scan_threshold_days": near_expiry_days
    })
    return summary


def get_alerts(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    alert_type: Optional[AlertType] = None,
    severity: Optional[AlertSeverity] = None,
    is_resolved: Optional[bool] = None
) -> Tuple[List[AlertOut], int]:
    query = db.query(Alert)
    if alert_type:
        query = query.filter(Alert.alert_type == alert_type)
    if severity:
        query = query.filter(Alert.severity == severity)
    if is_resolved is not None:
        query = query.filter(Alert.is_resolved == is_resolved)

    total = query.count()
    items = query.order_by(Alert.created_at.desc()).offset(skip).limit(limit).all()

    enriched = [
        AlertOut(
            id=a.id,
            alert_type=a.alert_type,
            severity=a.severity,
            medicine_id=a.medicine_id,
            batch_id=a.batch_id,
            message=a.message,
            is_resolved=a.is_resolved,
            resolved_at=a.resolved_at,
            created_at=a.created_at,
            medicine_name=a.medicine.name if a.medicine else None,
            batch_number=a.batch.batch_number if a.batch else None
        )
        for a in items
    ]
    return enriched, total


def resolve_alert(db: Session, alert_id: int) -> Optional[Alert]:
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if alert:
        alert.is_resolved = True
        alert.resolved_at = datetime.utcnow()
        db.commit()
        db.refresh(alert)
    return alert


def get_alerts_summary(db: Session) -> Dict[str, Any]:
    total_active = db.query(Alert).filter(Alert.is_resolved == False).count()
    near_expiry_count = db.query(Alert).filter(Alert.is_resolved == False, Alert.alert_type == AlertType.NEAR_EXPIRY).count()
    expired_count = db.query(Alert).filter(Alert.is_resolved == False, Alert.alert_type == AlertType.EXPIRED).count()
    low_stock_count = db.query(Alert).filter(Alert.is_resolved == False, Alert.alert_type.in_([AlertType.LOW_STOCK, AlertType.OUT_OF_STOCK])).count()
    critical_count = db.query(Alert).filter(Alert.is_resolved == False, Alert.severity == AlertSeverity.CRITICAL).count()
    warning_count = db.query(Alert).filter(Alert.is_resolved == False, Alert.severity == AlertSeverity.WARNING).count()

    return {
        "total_active_alerts": total_active,
        "near_expiry_count": near_expiry_count,
        "expired_count": expired_count,
        "low_stock_count": low_stock_count,
        "critical_count": critical_count,
        "warning_count": warning_count
    }
