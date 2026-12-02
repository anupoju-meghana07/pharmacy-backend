import io
import csv
from datetime import date, timedelta
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, asc
from app.models.sale import Sale, SaleItem, SaleStatus
from app.models.purchase import Purchase
from app.models.medicine import Medicine
from app.models.batch import Batch
from app.models.supplier import Supplier


def get_sales_analytics(
    db: Session,
    days: int = 30,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> Dict[str, Any]:
    today = date.today()
    if start_date and end_date:
        filter_start, filter_end = start_date, end_date
    else:
        filter_start, filter_end = today - timedelta(days=days), today

    period_query = db.query(Sale).filter(
        Sale.status == SaleStatus.COMPLETED,
        func.date(Sale.sale_date) >= filter_start,
        func.date(Sale.sale_date) <= filter_end
    )
    total_invoices = period_query.count()
    total_revenue = db.query(func.coalesce(func.sum(Sale.total_amount), 0.0)).filter(
        Sale.status == SaleStatus.COMPLETED,
        func.date(Sale.sale_date) >= filter_start,
        func.date(Sale.sale_date) <= filter_end
    ).scalar()

    today_invoices = db.query(Sale).filter(
        Sale.status == SaleStatus.COMPLETED, func.date(Sale.sale_date) == today
    ).count()
    today_revenue = db.query(func.coalesce(func.sum(Sale.total_amount), 0.0)).filter(
        Sale.status == SaleStatus.COMPLETED, func.date(Sale.sale_date) == today
    ).scalar()

    week_start = today - timedelta(days=7)
    week_invoices = db.query(Sale).filter(
        Sale.status == SaleStatus.COMPLETED, func.date(Sale.sale_date) >= week_start
    ).count()
    week_revenue = db.query(func.coalesce(func.sum(Sale.total_amount), 0.0)).filter(
        Sale.status == SaleStatus.COMPLETED, func.date(Sale.sale_date) >= week_start
    ).scalar()

    month_start = today - timedelta(days=30)
    month_invoices = db.query(Sale).filter(
        Sale.status == SaleStatus.COMPLETED, func.date(Sale.sale_date) >= month_start
    ).count()
    month_revenue = db.query(func.coalesce(func.sum(Sale.total_amount), 0.0)).filter(
        Sale.status == SaleStatus.COMPLETED, func.date(Sale.sale_date) >= month_start
    ).scalar()

    daily_records = db.query(
        func.date(Sale.sale_date).label("sale_day"),
        func.count(Sale.id).label("invoices_count"),
        func.coalesce(func.sum(Sale.total_amount), 0.0).label("revenue_sum")
    ).filter(
        Sale.status == SaleStatus.COMPLETED,
        func.date(Sale.sale_date) >= filter_start,
        func.date(Sale.sale_date) <= filter_end
    ).group_by(func.date(Sale.sale_date)).order_by(asc("sale_day")).all()

    daily_chart = [
        {
            "date": str(rec.sale_day),
            "invoices": int(rec.invoices_count),
            "revenue": round(float(rec.revenue_sum), 2)
        }
        for rec in daily_records
    ]

    payment_records = db.query(
        Sale.payment_method,
        func.count(Sale.id).label("tx_count"),
        func.coalesce(func.sum(Sale.total_amount), 0.0).label("method_revenue")
    ).filter(
        Sale.status == SaleStatus.COMPLETED,
        func.date(Sale.sale_date) >= filter_start,
        func.date(Sale.sale_date) <= filter_end
    ).group_by(Sale.payment_method).all()

    payment_breakdown = [
        {
            "method": rec.payment_method.value if hasattr(rec.payment_method, "value") else str(rec.payment_method),
            "transactions": int(rec.tx_count),
            "revenue": round(float(rec.method_revenue), 2)
        }
        for rec in payment_records
    ]

    return {
        "start_date": str(filter_start),
        "end_date": str(filter_end),
        "period_days": (filter_end - filter_start).days,
        "total_invoices": total_invoices,
        "total_revenue": round(float(total_revenue or 0.0), 2),
        "today": {"invoices": today_invoices, "revenue": round(float(today_revenue or 0.0), 2)},
        "weekly": {"invoices": week_invoices, "revenue": round(float(week_revenue or 0.0), 2)},
        "monthly": {"invoices": month_invoices, "revenue": round(float(month_revenue or 0.0), 2)},
        "daily_trend": daily_chart,
        "payment_methods": payment_breakdown
    }


def get_purchase_analytics(
    db: Session,
    days: int = 30,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> Dict[str, Any]:
    today = date.today()
    if start_date and end_date:
        filter_start, filter_end = start_date, end_date
    else:
        filter_start, filter_end = today - timedelta(days=days), today

    period_query = db.query(Purchase).filter(
        func.date(Purchase.purchase_date) >= filter_start,
        func.date(Purchase.purchase_date) <= filter_end
    )
    total_orders = period_query.count()
    total_spend = db.query(func.coalesce(func.sum(Purchase.total_amount), 0.0)).filter(
        func.date(Purchase.purchase_date) >= filter_start,
        func.date(Purchase.purchase_date) <= filter_end
    ).scalar()

    daily_purchases = db.query(
        func.date(Purchase.purchase_date).label("p_date"),
        func.count(Purchase.id).label("p_orders"),
        func.coalesce(func.sum(Purchase.total_amount), 0.0).label("p_spend")
    ).filter(
        func.date(Purchase.purchase_date) >= filter_start,
        func.date(Purchase.purchase_date) <= filter_end
    ).group_by(func.date(Purchase.purchase_date)).order_by(asc("p_date")).all()

    daily_chart = [
        {"date": str(rec.p_date), "orders": int(rec.p_orders), "spend": round(float(rec.p_spend), 2)}
        for rec in daily_purchases
    ]

    sup_records = db.query(
        Supplier.id,
        Supplier.name,
        func.count(Purchase.id).label("orders_count"),
        func.coalesce(func.sum(Purchase.total_amount), 0.0).label("spend_sum")
    ).join(Purchase, Supplier.id == Purchase.supplier_id).filter(
        func.date(Purchase.purchase_date) >= filter_start,
        func.date(Purchase.purchase_date) <= filter_end
    ).group_by(Supplier.id, Supplier.name).order_by(desc("spend_sum")).limit(10).all()

    supplier_spend = [
        {
            "supplier_id": rec.id,
            "supplier_name": rec.name,
            "orders_count": int(rec.orders_count),
            "spend": round(float(rec.spend_sum), 2)
        }
        for rec in sup_records
    ]

    return {
        "start_date": str(filter_start),
        "end_date": str(filter_end),
        "total_orders": total_orders,
        "total_spend": round(float(total_spend or 0.0), 2),
        "daily_trend": daily_chart,
        "top_suppliers": supplier_spend
    }


def get_medicine_movement_velocity(db: Session, limit: int = 10) -> Dict[str, Any]:
    fast_moving_query = db.query(
        Medicine.id,
        Medicine.name,
        func.coalesce(func.sum(SaleItem.quantity), 0).label("units_sold"),
        func.coalesce(func.sum(SaleItem.total_price), 0.0).label("revenue_generated")
    ).join(SaleItem, Medicine.id == SaleItem.medicine_id).join(
        Sale, SaleItem.sale_id == Sale.id
    ).filter(
        Sale.status == SaleStatus.COMPLETED
    ).group_by(Medicine.id, Medicine.name).order_by(desc("units_sold")).limit(limit).all()

    fast_moving = [
        {
            "medicine_id": row.id,
            "medicine_name": row.name,
            "units_sold": int(row.units_sold),
            "revenue": round(float(row.revenue_generated), 2)
        }
        for row in fast_moving_query
    ]

    all_meds = db.query(Medicine).filter(Medicine.is_active == True).all()
    sold_ids = {row.id for row in fast_moving_query}
    slow_moving = []
    for med in all_meds:
        if med.id not in sold_ids:
            slow_moving.append({
                "medicine_id": med.id,
                "medicine_name": med.name,
                "units_sold": 0,
                "revenue": 0.0
            })
        if len(slow_moving) >= limit:
            break

    return {"fast_moving": fast_moving, "slow_moving": slow_moving}


def get_suppliers_performance_report(db: Session) -> List[Dict[str, Any]]:
    today = date.today()
    suppliers = db.query(Supplier).filter(Supplier.is_active == True).all()
    report = []

    for sup in suppliers:
        purch_stats = db.query(
            func.count(Purchase.id).label("orders_count"),
            func.coalesce(func.sum(Purchase.total_amount), 0.0).label("total_spent")
        ).filter(Purchase.supplier_id == sup.id).first()

        orders_count = int(purch_stats.orders_count) if purch_stats else 0
        total_spent = float(purch_stats.total_spent) if purch_stats else 0.0
        batches_count = db.query(Batch).filter(Batch.supplier_id == sup.id).count()
        active_units = db.query(func.coalesce(func.sum(Batch.available_quantity), 0)).filter(
            Batch.supplier_id == sup.id,
            Batch.is_active == True,
            Batch.available_quantity > 0,
            Batch.expiry_date > today
        ).scalar()
        expired_count = db.query(Batch).filter(
            Batch.supplier_id == sup.id,
            Batch.available_quantity > 0,
            Batch.expiry_date <= today
        ).count()

        report.append({
            "supplier_id": sup.id,
            "supplier_name": sup.name,
            "contact_person": sup.contact_person or "—",
            "phone": sup.phone,
            "email": sup.email or "—",
            "total_orders": orders_count,
            "total_spend": round(total_spent, 2),
            "batches_supplied": batches_count,
            "active_stock_units": int(active_units or 0),
            "expired_batches_count": expired_count
        })

    report.sort(key=lambda s: s["total_spend"], reverse=True)
    return report


def generate_sales_csv(db: Session, start_date: Optional[date] = None, end_date: Optional[date] = None) -> str:
    query = db.query(Sale).filter(Sale.status == SaleStatus.COMPLETED)
    if start_date:
        query = query.filter(func.date(Sale.sale_date) >= start_date)
    if end_date:
        query = query.filter(func.date(Sale.sale_date) <= end_date)

    sales = query.order_by(Sale.sale_date.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Invoice Number", "Sale Date", "Source", "Customer Name", "Customer Phone",
        "Subtotal", "Discount", "Tax", "Shipping", "Total Amount", "Payment Method", "Status"
    ])
    for s in sales:
        writer.writerow([
            s.invoice_number,
            s.sale_date.strftime("%Y-%m-%d %H:%M:%S") if s.sale_date else "",
            s.order_source.value if hasattr(s.order_source, "value") else str(s.order_source),
            s.customer_name or "Walk-in",
            s.customer_phone or "",
            f"{float(s.subtotal):.2f}",
            f"{float(s.discount):.2f}",
            f"{float(s.tax):.2f}",
            f"{float(s.shipping_fee):.2f}",
            f"{float(s.total_amount):.2f}",
            s.payment_method.value if hasattr(s.payment_method, "value") else str(s.payment_method),
            s.status.value if hasattr(s.status, "value") else str(s.status)
        ])
    return output.getvalue()


def generate_inventory_csv(db: Session) -> str:
    batches = db.query(Batch).filter(Batch.is_active == True).order_by(Batch.medicine_id, Batch.expiry_date.asc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Medicine Name", "Batch Number", "Category", "Supplier",
        "Mfg Date", "Expiry Date", "Available Qty", "Initial Qty",
        "Purchase Price", "Selling Price", "Valuation (Purchase)", "Status"
    ])
    today = date.today()
    for b in batches:
        med_name = b.medicine.name if b.medicine else ""
        cat_name = b.medicine.category.name if b.medicine and b.medicine.category else ""
        sup_name = b.supplier.name if b.supplier else "N/A"
        val = float(b.available_quantity) * float(b.purchase_price)
        status_label = "EXPIRED" if b.expiry_date <= today else "NEAR EXPIRY" if (b.expiry_date - today).days <= 90 else "ACTIVE"
        writer.writerow([
            med_name,
            b.batch_number,
            cat_name,
            sup_name,
            b.manufacturing_date.strftime("%Y-%m-%d") if b.manufacturing_date else "",
            b.expiry_date.strftime("%Y-%m-%d") if b.expiry_date else "",
            b.available_quantity,
            b.initial_quantity,
            f"{float(b.purchase_price):.2f}",
            f"{float(b.selling_price):.2f}",
            f"{val:.2f}",
            status_label
        ])
    return output.getvalue()


def generate_purchases_csv(db: Session, start_date: Optional[date] = None, end_date: Optional[date] = None) -> str:
    query = db.query(Purchase)
    if start_date:
        query = query.filter(func.date(Purchase.purchase_date) >= start_date)
    if end_date:
        query = query.filter(func.date(Purchase.purchase_date) <= end_date)

    purchases = query.order_by(Purchase.purchase_date.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Invoice Number", "Purchase Date", "Supplier Name", "Items Count", "Total Amount", "Status", "Notes"])
    for p in purchases:
        sup_name = p.supplier.name if p.supplier else f"Supplier #{p.supplier_id}"
        writer.writerow([
            p.invoice_number,
            p.purchase_date.strftime("%Y-%m-%d %H:%M:%S") if p.purchase_date else "",
            sup_name,
            len(p.items) if p.items else 0,
            f"{float(p.total_amount):.2f}",
            p.status.value if hasattr(p.status, "value") else str(p.status),
            p.notes or ""
        ])
    return output.getvalue()


def generate_suppliers_csv(db: Session) -> str:
    data = get_suppliers_performance_report(db)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Supplier ID", "Supplier Name", "Contact Person", "Phone", "Email",
        "Total Orders", "Total Spend", "Batches Supplied", "Active Units", "Expired Batches"
    ])
    for s in data:
        writer.writerow([
            s["supplier_id"], s["supplier_name"], s["contact_person"], s["phone"], s["email"],
            s["total_orders"], f"{s['total_spend']:.2f}", s["batches_supplied"],
            s["active_stock_units"], s["expired_batches_count"]
        ])
    return output.getvalue()
