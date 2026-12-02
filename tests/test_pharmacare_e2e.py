import os
import sys
import time
from datetime import date, timedelta
from decimal import Decimal
from fastapi.testclient import TestClient
from dotenv import load_dotenv

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
load_dotenv()

from app.main import app
from app.database import SessionLocal
from app.models import (
    User, Category, Supplier, Medicine, Batch,
    Purchase, PurchaseItem, Sale, SaleItem, StockMovement, Alert,
    CustomerFavorite, CustomerWishlist
)

client = TestClient(app)


def test_pharmacare_unified_e2e():
    print("=" * 80)
    print("PHARMACARE UNIFIED STOREFRONT + EXCLUSIVE ADMIN E2E VERIFICATION")
    print("=" * 80)

    # 1. Health & Public Catalog
    res_root = client.get("/")
    assert res_root.status_code == 200
    assert res_root.json()["status"] == "online"

    res_db = client.get("/db-health")
    assert res_db.status_code == 200
    assert res_db.json()["status"] == "healthy"
    print("[PASS] 1. System & MySQL Database health verified.")

    res_catalog = client.get("/api/store/medicines")
    assert res_catalog.status_code == 200
    catalog = res_catalog.json()
    assert len(catalog) >= 10, f"Expected >= 10 seeded medicines, got {len(catalog)}"
    print(f"[PASS] 2. Public Storefront catalog returned {len(catalog)} live medicines.")

    ts = int(time.time())

    # 2. Customer Registration & Exclusive Admin Protection
    res_block_reg = client.post("/api/auth/register", json={
        "name": "Fake Admin",
        "email": "anupojumeghana07@gmail.com",
        "password": "Password@123"
    })
    assert res_block_reg.status_code == 400
    print("[PASS] 3. Self-registration over Meghana's admin email blocked (HTTP 400).")

    cust_email = f"customer_{ts}@example.com"
    res_reg = client.post("/api/auth/register", json={
        "name": "Test Customer",
        "email": cust_email,
        "password": "Customer@123"
    })
    assert res_reg.status_code == 201, res_reg.text
    cust_data = res_reg.json()
    assert cust_data["user"]["role"] == "customer"
    assert cust_data["user"]["is_authorized_admin"] is False
    cust_headers = {"Authorization": f"Bearer {cust_data['access_token']}"}
    cust_id = cust_data["user"]["id"]
    print(f"[PASS] 4. Customer registration created SQL account (ID: {cust_id}, role=customer).")

    # Verify strict 403 Forbidden on Admin routes for Customer
    for admin_path in [
        "/api/inventory/summary",
        "/api/users",
        "/api/medicines",
        "/api/batches",
        "/api/purchases",
        "/api/sales",
        "/api/alerts",
        "/api/reports/sales",
    ]:
        r = client.get(admin_path, headers=cust_headers)
        assert r.status_code == 403, f"Customer accessed admin route {admin_path} with {r.status_code}!"
    print("[PASS] 5. Strict RBAC verified: Customer receives 403 Forbidden across all Admin endpoints.")

    # 3. Customer Favorites & Wishlist Persistence
    sample_med_id = catalog[0]["id"]
    res_fav_add = client.post(f"/api/store/favorites/{sample_med_id}", headers=cust_headers)
    assert res_fav_add.status_code == 200
    assert any(m["id"] == sample_med_id for m in res_fav_add.json())

    res_wish_add = client.post(f"/api/store/wishlist/{sample_med_id}", headers=cust_headers)
    assert res_wish_add.status_code == 200
    assert any(m["id"] == sample_med_id for m in res_wish_add.json())

    res_fav_del = client.delete(f"/api/store/favorites/{sample_med_id}", headers=cust_headers)
    assert res_fav_del.status_code == 200
    assert len(res_fav_del.json()) == 0
    print("[PASS] 6. Customer Favorites & Wishlist persisted & synced in MySQL.")

    # 4. Authorized Sole Admin Login (Meghana)
    res_admin_login = client.post("/api/auth/login", json={
        "email": "anupojumeghana07@gmail.com",
        "password": "Megha@123"
    })
    assert res_admin_login.status_code == 200, res_admin_login.text
    admin_json = res_admin_login.json()
    assert admin_json["user"]["role"] == "admin"
    assert admin_json["user"]["is_authorized_admin"] is True
    admin_headers = {"Authorization": f"Bearer {admin_json['access_token']}"}
    print("[PASS] 7. Meghana authenticated as Exclusive Administrator.")

    # 5. Admin Creates Test Category, Supplier, Medicine & Multi-Batch FEFO Setup
    res_cat = client.post("/api/categories", json={"name": f"E2E Cat {ts}"}, headers=admin_headers)
    assert res_cat.status_code == 201
    cat_id = res_cat.json()["id"]

    res_sup = client.post("/api/suppliers", json={"name": f"E2E Sup {ts}", "phone": "9998887776"}, headers=admin_headers)
    assert res_sup.status_code == 201
    sup_id = res_sup.json()["id"]

    res_med = client.post("/api/medicines", json={
        "name": f"E2E Test Tablet {ts}",
        "generic_name": "Test Compound",
        "brand": "PharmaTest",
        "category_id": cat_id,
        "unit_price": "100.00",
        "dosage_form": "Tablet",
        "strength": "500mg",
        "reorder_threshold": 15
    }, headers=admin_headers)
    assert res_med.status_code == 201
    med_id = res_med.json()["id"]

    # Create Expired Batch (must never be sold) + Near-expiry Batch (10 units) + Reserve Batch (20 units)
    res_exp_bat = client.post("/api/batches", json={
        "batch_number": f"EXP-{ts}",
        "medicine_id": med_id,
        "supplier_id": sup_id,
        "expiry_date": (date.today() - timedelta(days=5)).isoformat(),
        "purchase_price": "50.00",
        "selling_price": "100.00",
        "initial_quantity": 10
    }, headers=admin_headers)
    assert res_exp_bat.status_code == 201
    exp_batch_id = res_exp_bat.json()["id"]

    res_po = client.post("/api/purchases", json={
        "invoice_number": f"PO-E2E-{ts}",
        "supplier_id": sup_id,
        "items": [
            {
                "medicine_id": med_id,
                "batch_number": f"FEFO-1-{ts}",
                "expiry_date": (date.today() + timedelta(days=40)).isoformat(),
                "unit_cost": "55.00",
                "selling_price": "100.00",
                "quantity": 10
            },
            {
                "medicine_id": med_id,
                "batch_number": f"FEFO-2-{ts}",
                "expiry_date": (date.today() + timedelta(days=200)).isoformat(),
                "unit_cost": "55.00",
                "selling_price": "100.00",
                "quantity": 20
            }
        ]
    }, headers=admin_headers)
    assert res_po.status_code == 201
    purchase_id = res_po.json()["id"]
    print("[PASS] 8. Admin created multi-batch FEFO inventory + expired quarantine batch (active stock = 30).")

    # Verify Storefront shows ONLY non-expired 30 units
    res_store_med = client.get(f"/api/store/medicines/{med_id}")
    assert res_store_med.status_code == 200
    assert res_store_med.json()["stock"] == 30

    # 6. Online Customer Checkout with PHARMA20 Coupon & Multi-Batch FEFO Deduction (18 units: drains 10 from FEFO-1 + 8 from FEFO-2)
    res_order = client.post("/api/store/orders", json={
        "items": [{"medicine_id": med_id, "quantity": 18}],
        "shippingAddress": {
            "fullName": "Test Customer",
            "phone": "9876543210",
            "street": "123 Health Ave",
            "city": "Hyderabad",
            "state": "Telangana",
            "pincode": "500081"
        },
        "paymentMethod": "upi",
        "paymentLabel": "UPI (GPAY)",
        "couponCode": "PHARMA20"
    }, headers=cust_headers)
    assert res_order.status_code == 201, res_order.text
    order_json = res_order.json()
    assert order_json["subtotal"] == 1800.0
    assert order_json["discount"] == 360.0  # 20% off 1800
    assert order_json["shipping"] == 0.0    # Free over 499
    assert order_json["totalAmount"] == 1440.0
    assert len(order_json["items"]) == 2    # Split across 2 batches by FEFO
    order_code = order_json["orderId"]
    sale_id = order_json["id"]

    # Check stock decreased to 12 (below threshold 15 -> triggers low-stock alert!)
    res_store_after = client.get(f"/api/store/medicines/{med_id}")
    assert res_store_after.json()["stock"] == 12
    print(f"[PASS] 9. Online Order #{order_code} processed via FEFO (10 + 8 split, PHARMA20 verified, stock=12).")

    # Verify Customer can view their order history
    res_my_orders = client.get("/api/store/orders", headers=cust_headers)
    assert res_my_orders.status_code == 200
    assert any(o["orderId"] == order_code for o in res_my_orders.json())

    # Verify Overdraw (> 12 remaining, even though 10 expired units exist!) is strictly blocked
    res_overdraw = client.post("/api/store/orders", json={
        "items": [{"medicine_id": med_id, "quantity": 15}],
        "shippingAddress": {
            "fullName": "Test Customer",
            "phone": "9876543210",
            "street": "123 Health Ave",
            "city": "Hyderabad",
            "state": "Telangana",
            "pincode": "500081"
        },
        "paymentMethod": "cod"
    }, headers=cust_headers)
    assert res_overdraw.status_code == 400
    print("[PASS] 10. Expired batch excluded & overdraw strictly blocked with HTTP 400.")

    # 7. Admin Alerts Scan & Analytics Verification
    res_scan = client.post("/api/alerts/scan?near_expiry_days=90", headers=admin_headers)
    assert res_scan.status_code == 200

    res_sales_rep = client.get("/api/reports/sales?days=30", headers=admin_headers)
    assert res_sales_rep.status_code == 200
    assert res_sales_rep.json()["today"]["revenue"] >= 1440.0

    for export_path in [
        "/api/reports/export/sales-csv",
        "/api/reports/export/inventory-csv",
        "/api/reports/export/purchases-csv",
        "/api/reports/export/suppliers-csv",
    ]:
        r_csv = client.get(export_path, headers=admin_headers)
        assert r_csv.status_code == 200
        assert "text/csv" in r_csv.headers["content-type"]
    print("[PASS] 11. Admin Alerts, Sales Analytics, and all 4 CSV exports verified.")

    # 8. Cleanup E2E Test Fixtures
    db = SessionLocal()
    try:
        db.query(CustomerFavorite).filter(CustomerFavorite.user_id == cust_id).delete(synchronize_session=False)
        db.query(CustomerWishlist).filter(CustomerWishlist.user_id == cust_id).delete(synchronize_session=False)
        db.query(Alert).filter(Alert.medicine_id == med_id).delete(synchronize_session=False)
        db.query(StockMovement).filter(StockMovement.medicine_id == med_id).delete(synchronize_session=False)
        db.query(SaleItem).filter(SaleItem.medicine_id == med_id).delete(synchronize_session=False)
        db.query(Sale).filter(Sale.id == sale_id).delete(synchronize_session=False)
        db.query(PurchaseItem).filter(PurchaseItem.medicine_id == med_id).delete(synchronize_session=False)
        db.query(Purchase).filter(Purchase.id == purchase_id).delete(synchronize_session=False)
        db.query(Batch).filter(Batch.medicine_id == med_id).delete(synchronize_session=False)
        db.query(Medicine).filter(Medicine.id == med_id).delete(synchronize_session=False)
        db.query(Supplier).filter(Supplier.id == sup_id).delete(synchronize_session=False)
        db.query(Category).filter(Category.id == cat_id).delete(synchronize_session=False)
        db.query(User).filter(User.id == cust_id).delete(synchronize_session=False)
        db.commit()
        print(" -> E2E test fixtures purged. Database clean.")
    finally:
        db.close()

    print("=" * 80)
    print("ALL PHARMACARE STOREFRONT & EXCLUSIVE ADMIN E2E TESTS PASSED (100%)")
    print("=" * 80)


if __name__ == "__main__":
    test_pharmacare_unified_e2e()
