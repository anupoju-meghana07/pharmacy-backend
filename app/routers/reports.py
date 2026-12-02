from datetime import date
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.services.inventory_service import get_inventory_summary
from app.services.report_service import (
    get_sales_analytics,
    get_purchase_analytics,
    get_medicine_movement_velocity,
    get_suppliers_performance_report,
    generate_sales_csv,
    generate_inventory_csv,
    generate_purchases_csv,
    generate_suppliers_csv
)
from app.services.auth_deps import require_admin

router = APIRouter(prefix="/api/reports", tags=["Admin - Reports & Analytics"])


@router.get("/sales")
def read_sales_analytics(
    days: int = Query(30, ge=1, le=365),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
) -> Dict[str, Any]:
    return get_sales_analytics(db, days=days, start_date=start_date, end_date=end_date)


@router.get("/purchases")
def read_purchase_analytics(
    days: int = Query(30, ge=1, le=365),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
) -> Dict[str, Any]:
    return get_purchase_analytics(db, days=days, start_date=start_date, end_date=end_date)


@router.get("/inventory-valuation")
def read_inventory_valuation_report(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
) -> Dict[str, Any]:
    return get_inventory_summary(db)


@router.get("/movement-velocity")
def read_movement_velocity(
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
) -> Dict[str, Any]:
    return get_medicine_movement_velocity(db, limit=limit)


@router.get("/suppliers")
def read_suppliers_report(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
) -> List[Dict[str, Any]]:
    return get_suppliers_performance_report(db)


@router.get("/export/sales-csv")
def export_sales_csv_report(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    csv_content = generate_sales_csv(db, start_date=start_date, end_date=end_date)
    filename = f"sales_report_{date.today().strftime('%Y%m%d')}.csv"
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/export/inventory-csv")
def export_inventory_csv_report(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    csv_content = generate_inventory_csv(db)
    filename = f"inventory_report_{date.today().strftime('%Y%m%d')}.csv"
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/export/purchases-csv")
def export_purchases_csv_report(
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    csv_content = generate_purchases_csv(db, start_date=start_date, end_date=end_date)
    filename = f"purchases_report_{date.today().strftime('%Y%m%d')}.csv"
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/export/suppliers-csv")
def export_suppliers_csv_report(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    csv_content = generate_suppliers_csv(db)
    filename = f"suppliers_report_{date.today().strftime('%Y%m%d')}.csv"
    return Response(content=csv_content, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"})
