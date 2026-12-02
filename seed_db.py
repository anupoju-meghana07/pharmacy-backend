import json
from datetime import date, datetime, timedelta
from decimal import Decimal
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()

from app.database import Base, engine, SessionLocal, ensure_database_exists
from app.models import (
    User, UserRole, Category, Supplier, Medicine, Batch,
    Purchase, PurchaseItem, PurchaseStatus, StockMovement, MovementType
)
from app.services.security import hash_password, PRIMARY_ADMIN_EMAIL
from app.services.alert_service import scan_and_generate_alerts


INITIAL_MEDICINES = [
    {
        "name": "Dolo 650",
        "generic_name": "Paracetamol 650mg",
        "brand": "Micro Labs",
        "category": "Pain Relief",
        "manufacturer": "Micro Labs Limited",
        "description": "Paracetamol tablets commonly used for temporary relief of fever and mild to moderate pain.",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQGOUx6jILXnAtHPSIEAXc4Tn-mcQVEBswtNzQ-oh8wrw&s=10",
        "dosage_form": "Tablet",
        "strength": "650 mg",
        "purchase_price": Decimal("18.00"),
        "unit_price": Decimal("30.00"),
        "stock": 120,
        "rating": Decimal("4.8"),
        "highlight": "Fever Relief",
        "features": ["Tablet form", "650 mg strength", "Pack of 15 tablets"],
        "expiry_days": 365,
        "reorder_threshold": 25,
    },
    {
        "name": "Crocin Advance",
        "generic_name": "Paracetamol 500mg",
        "brand": "Crocin",
        "category": "Pain Relief",
        "manufacturer": "Haleon",
        "description": "Paracetamol-based fast action medicine used for temporary relief of headaches, body pain and fever.",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRrCSN8k0iZ2Gti7wWEyAJrnaygQMv8pS9neMbwFSdxNg&s=10",
        "dosage_form": "Tablet",
        "strength": "500 mg",
        "purchase_price": Decimal("15.00"),
        "unit_price": Decimal("25.00"),
        "stock": 90,
        "rating": Decimal("4.6"),
        "highlight": "Pain Relief",
        "features": ["Tablet form", "500 mg strength", "Pack of 15 tablets"],
        "expiry_days": 320,
        "reorder_threshold": 20,
    },
    {
        "name": "Limcee Vitamin C",
        "generic_name": "Ascorbic Acid 500mg",
        "brand": "Abbott",
        "category": "Vitamins",
        "manufacturer": "Abbott",
        "description": "Vitamin C chewable dietary supplement formulated for immune health support and skin vitality.",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSUZCxERn942hp1-XznKJNLcrbhzZZTHyDvfyjpv7Sk6Q&s=10",
        "dosage_form": "Chewable Tablet",
        "strength": "500 mg",
        "purchase_price": Decimal("21.00"),
        "unit_price": Decimal("35.00"),
        "stock": 75,
        "rating": Decimal("4.7"),
        "highlight": "Vitamin Supplement",
        "features": ["Chewable tablet", "500 mg strength", "Orange flavour"],
        "expiry_days": 280,
        "reorder_threshold": 20,
    },
    {
        "name": "Cetirizine (Cetcip 10)",
        "generic_name": "Cetirizine Hydrochloride 10mg",
        "brand": "Cipla",
        "category": "Allergy",
        "manufacturer": "Cipla Limited",
        "description": "Non-drowsy antihistamine medicine used to relieve allergy symptoms such as runny nose, sneezing and hives.",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcT3CvZMw5S-BAp76w6cNEWwaIHV6ZUIcA1N0XdUzSLHHA&s=10",
        "dosage_form": "Tablet",
        "strength": "10 mg",
        "purchase_price": Decimal("11.00"),
        "unit_price": Decimal("20.00"),
        "stock": 100,
        "rating": Decimal("4.5"),
        "highlight": "Allergy Care",
        "features": ["Tablet form", "10 mg strength", "Pack of 10 tablets"],
        "expiry_days": 300,
        "reorder_threshold": 20,
    },
    {
        "name": "Digene Antacid Chewable",
        "generic_name": "Magnesium Hydroxide + Simethicone",
        "brand": "Abbott",
        "category": "Digestive Health",
        "manufacturer": "Abbott",
        "description": "Antacid chewable tablet providing dual action relief from acidity, heartburn, and gas discomfort.",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRP5bCp5do5jbkKpwdLjtT33sztNNNTbPG4ykn3Y6rWuA&s=10",
        "dosage_form": "Tablet",
        "strength": "Standard",
        "purchase_price": Decimal("18.00"),
        "unit_price": Decimal("30.00"),
        "stock": 65,
        "rating": Decimal("4.6"),
        "highlight": "Digestive Care",
        "features": ["Chewable tablet", "Mint flavour", "Pack of 15 tablets"],
        "expiry_days": 240,
        "reorder_threshold": 15,
    },
    {
        "name": "Benadryl Cough Syrup",
        "generic_name": "Diphenhydramine + Ammonium Chloride",
        "brand": "Benadryl",
        "category": "Cough and Cold",
        "manufacturer": "Johnson & Johnson",
        "description": "Effective clinical cough syrup formulated for soothing chest congestion and cough suppression.",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSQbHLuF_aJwJE3UFWWsAnF9Bo0t1QJdDFyIV3GjNSN7Q&s=10",
        "dosage_form": "Syrup",
        "strength": "100 ml",
        "purchase_price": Decimal("78.00"),
        "unit_price": Decimal("120.00"),
        "stock": 40,
        "rating": Decimal("4.5"),
        "highlight": "Cough Care",
        "features": ["Syrup form", "Bottle packaging (100ml)", "Pediatric & adult formulation"],
        "expiry_days": 65,  # Near-expiry example for Admin Dashboard surveillance
        "reorder_threshold": 15,
    },
    {
        "name": "ORS Electral Powder",
        "generic_name": "Oral Rehydration Salts WHO Formula",
        "brand": "Electral",
        "category": "Hydration",
        "manufacturer": "FDC Limited",
        "description": "WHO-standard oral rehydration salts powder used to restore vital body fluids and electrolyte balance.",
        "image_url": "https://www.electral.in/images/products/prepeare-ors.png",
        "dosage_form": "Powder",
        "strength": "21.8g Sachet",
        "purchase_price": Decimal("12.00"),
        "unit_price": Decimal("22.00"),
        "stock": 85,
        "rating": Decimal("4.7"),
        "highlight": "Hydration Support",
        "features": ["Powder form", "Single sachet 21.8g", "Mix with 1L drinking water"],
        "expiry_days": 210,
        "reorder_threshold": 20,
    },
    {
        "name": "Vicks VapoRub",
        "generic_name": "Menthol + Camphor + Eucalyptus Oil",
        "brand": "Vicks",
        "category": "Personal Care",
        "manufacturer": "Procter & Gamble",
        "description": "Topical vapour rub ointment with menthol, camphor and eucalyptus for instant cold and nasal relief.",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQ9a4sY_2ndQGfn-PjNpjAgmPuBYgqAAfjyXX2H4Qk-uA&s=10",
        "dosage_form": "Ointment",
        "strength": "50 ml",
        "purchase_price": Decimal("48.00"),
        "unit_price": Decimal("75.00"),
        "stock": 45,
        "rating": Decimal("4.8"),
        "highlight": "Cold Care",
        "features": ["Topical application", "Jar packaging (50g)", "Fast vapour inhalation relief"],
        "expiry_days": 190,
        "reorder_threshold": 15,
    },
    {
        "name": "Becosules Z Capsules",
        "generic_name": "Vitamin B-Complex with Zinc",
        "brand": "Pfizer",
        "category": "Vitamins",
        "manufacturer": "Pfizer",
        "description": "Essential Vitamin B-complex and Zinc formulation for vitality, cellular energy and mouth ulcer relief.",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRZ3WS2pmjrcdfpTciH8rU86h1U3ZIn4mdJceTYZHenDw&s=10",
        "dosage_form": "Capsule",
        "strength": "B-Complex + Zinc",
        "purchase_price": Decimal("27.00"),
        "unit_price": Decimal("45.00"),
        "stock": 70,
        "rating": Decimal("4.7"),
        "highlight": "Vitamin B Complex",
        "features": ["Capsule form", "Vitamin supplement", "Strip of 20 capsules"],
        "expiry_days": 45,  # Near-expiry batch to showcase FEFO & alerts
        "reorder_threshold": 20,
    },
    {
        "name": "Naproxen",
        "generic_name": "Naproxen Sodium 500mg",
        "brand": "Casdom-NP 500",
        "category": "Pain Relief",
        "manufacturer": "RPG Life Sciences",
        "description": "Non-steroidal anti-inflammatory formulation indicated for migraine management and severe joint pain.",
        "image_url": "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRaHJLm_jol23rx6a9Z-4njIsUYy612TfQvr5-9OonP2w&s=10",
        "dosage_form": "Tablet",
        "strength": "500 mg",
        "purchase_price": Decimal("32.00"),
        "unit_price": Decimal("55.00"),
        "stock": 50,
        "rating": Decimal("4.6"),
        "highlight": "Migraine & Joint Relief",
        "features": ["Tablet form", "500 mg strength", "Strip of 10 tablets"],
        "expiry_days": 340,
        "reorder_threshold": 15,
    },
]


def seed_database():
    print("Ensuring MySQL database exists...")
    ensure_database_exists()

    print("Creating relational schema tables...")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # 1. Seed Sole Administrator (Meghana)
        admin_user = db.query(User).filter(User.email == PRIMARY_ADMIN_EMAIL).first()
        if not admin_user:
            admin_user = User(
                username="meghana_admin",
                email=PRIMARY_ADMIN_EMAIL,
                password_hash=hash_password("Megha@123"),
                full_name="Meghana (Admin)",
                role=UserRole.ADMIN,
                is_active=True
            )
            db.add(admin_user)
            db.flush()
            print(f" -> Created Sole Admin: {PRIMARY_ADMIN_EMAIL}")
        else:
            admin_user.role = UserRole.ADMIN
            admin_user.password_hash = hash_password("Megha@123")
            print(f" -> Verified Sole Admin: {PRIMARY_ADMIN_EMAIL}")

        # 2. Seed Demo Customer Account
        demo_customer = db.query(User).filter(User.email == "user@pharma.com").first()
        if not demo_customer:
            demo_customer = User(
                username="demo_customer",
                email="user@pharma.com",
                password_hash=hash_password("user123"),
                full_name="Demo Customer",
                role=UserRole.CUSTOMER,
                is_active=True
            )
            db.add(demo_customer)
            db.flush()
            print(" -> Created Demo Customer: user@pharma.com")

        # 3. Seed Categories
        cat_names = [
            "Pain Relief", "Vitamins", "Allergy", "Digestive Health",
            "Cough and Cold", "Hydration", "Personal Care"
        ]
        cat_map = {}
        for cname in cat_names:
            cat = db.query(Category).filter(Category.name == cname).first()
            if not cat:
                cat = Category(name=cname, description=f"{cname} clinical formulations & healthcare supplies", is_active=True)
                db.add(cat)
                db.flush()
            cat_map[cname] = cat

        # 4. Seed Suppliers
        suppliers_data = [
            {"name": "Micro Labs Wholesale", "contact_person": "Rajesh Sharma", "phone": "+91-9845011223", "email": "orders@microlabs.example.com", "address": "Bengaluru Pharma Hub"},
            {"name": "Abbott Clinical Distributors", "contact_person": "Ananya Iyer", "phone": "+91-9820022334", "email": "supply@abbottdist.example.com", "address": "Mumbai Logistics Park"},
            {"name": "Cipla MedSupply Logistics", "contact_person": "Vikram Reddy", "phone": "+91-9849033445", "email": "dispatch@ciplamed.example.com", "address": "Hyderabad Genome Valley"},
        ]
        sup_objs = []
        for sdata in suppliers_data:
            sup = db.query(Supplier).filter(Supplier.name == sdata["name"]).first()
            if not sup:
                sup = Supplier(**sdata, is_active=True)
                db.add(sup)
                db.flush()
            sup_objs.append(sup)

        # 5. Seed Medicines, Initial Batches, Purchase Ledger & Stock Movements
        existing_meds_count = db.query(Medicine).count()
        if existing_meds_count == 0:
            today = date.today()
            po = Purchase(
                invoice_number="PO-INIT-202601",
                supplier_id=sup_objs[0].id,
                user_id=admin_user.id,
                purchase_date=datetime.utcnow() - timedelta(days=3),
                total_amount=Decimal("0.00"),
                status=PurchaseStatus.RECEIVED,
                notes="Initial PharmaCare opening inventory stock intake"
            )
            db.add(po)
            db.flush()
            po_total = Decimal("0.00")

            for idx, mdata in enumerate(INITIAL_MEDICINES, start=1):
                cat = cat_map[mdata["category"]]
                sup = sup_objs[(idx - 1) % len(sup_objs)]
                med = Medicine(
                    name=mdata["name"],
                    generic_name=mdata["generic_name"],
                    brand=mdata["brand"],
                    category_id=cat.id,
                    manufacturer=mdata["manufacturer"],
                    description=mdata["description"],
                    image_url=mdata["image_url"],
                    dosage_form=mdata["dosage_form"],
                    strength=mdata["strength"],
                    unit_price=mdata["unit_price"],
                    rating=mdata["rating"],
                    highlight=mdata["highlight"],
                    features_json=json.dumps(mdata["features"]),
                    reorder_threshold=mdata["reorder_threshold"],
                    is_active=True
                )
                db.add(med)
                db.flush()

                # Create primary batch + secondary FEFO reserve batch for items with >= 70 stock
                total_qty = mdata["stock"]
                near_qty = min(20, total_qty) if total_qty >= 70 else total_qty
                later_qty = total_qty - near_qty

                b1 = Batch(
                    batch_number=f"LOT-{idx:02d}A",
                    medicine_id=med.id,
                    supplier_id=sup.id,
                    manufacturing_date=today - timedelta(days=45),
                    expiry_date=today + timedelta(days=mdata["expiry_days"]),
                    purchase_price=mdata["purchase_price"],
                    selling_price=mdata["unit_price"],
                    initial_quantity=near_qty,
                    available_quantity=near_qty,
                    is_active=True
                )
                db.add(b1)
                db.flush()

                line1_cost = Decimal(str(near_qty)) * mdata["purchase_price"]
                po_total += line1_cost
                db.add(PurchaseItem(purchase_id=po.id, medicine_id=med.id, batch_id=b1.id, quantity=near_qty, unit_cost=mdata["purchase_price"], total_cost=line1_cost))
                db.add(StockMovement(medicine_id=med.id, batch_id=b1.id, movement_type=MovementType.PURCHASE, quantity=near_qty, balance_after=near_qty, reference_id=po.invoice_number, notes="Initial batch stock intake", user_id=admin_user.id))

                if later_qty > 0:
                    b2 = Batch(
                        batch_number=f"LOT-{idx:02d}B",
                        medicine_id=med.id,
                        supplier_id=sup.id,
                        manufacturing_date=today - timedelta(days=15),
                        expiry_date=today + timedelta(days=mdata["expiry_days"] + 240),
                        purchase_price=mdata["purchase_price"],
                        selling_price=mdata["unit_price"],
                        initial_quantity=later_qty,
                        available_quantity=later_qty,
                        is_active=True
                    )
                    db.add(b2)
                    db.flush()
                    line2_cost = Decimal(str(later_qty)) * mdata["purchase_price"]
                    po_total += line2_cost
                    db.add(PurchaseItem(purchase_id=po.id, medicine_id=med.id, batch_id=b2.id, quantity=later_qty, unit_cost=mdata["purchase_price"], total_cost=line2_cost))
                    db.add(StockMovement(medicine_id=med.id, batch_id=b2.id, movement_type=MovementType.PURCHASE, quantity=later_qty, balance_after=later_qty, reference_id=po.invoice_number, notes="Secondary FEFO reserve batch intake", user_id=admin_user.id))

            po.total_amount = po_total
            db.commit()
            print(f" -> Seeded {len(INITIAL_MEDICINES)} PharmaCare medicines, FEFO batches, and initial purchase invoice.")

        db.commit()

        # Run initial alert scan
        alert_res = scan_and_generate_alerts(db, near_expiry_days=90)
        print(f" -> Initial Alert Engine Scan: {alert_res}")
        print("Database initialization & seeding complete!")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
