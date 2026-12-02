# PharmaCare Backend — FastAPI + SQLAlchemy + MySQL

Production REST API powering the **PharmaCare Customer Storefront** and **Enterprise Pharmacy Inventory & Expiry Management Panel**.

- **Backend Repository**: [anupoju-meghana07/pharmacy-backend](https://github.com/anupoju-meghana07/pharmacy-backend)
- **Frontend Repository**: [anupoju-meghana07/pharmacy-frontend](https://github.com/anupoju-meghana07/pharmacy-frontend)

---

## Tech Stack
- **FastAPI** + **Uvicorn** + **Pydantic v2**
- **SQLAlchemy 2.0** + **PyMySQL** + **Cryptography** (supports local MySQL 8.0 and TLS cloud MySQL / TiDB Cloud)
- **Auth & Security**: Salted `bcrypt` password hashing + `HS256` JWT Bearer authentication + server-side `require_admin` RBAC guard (`ADMIN_EMAIL=anupojumeghana07@gmail.com`)

---

## API Modules (`app/routers/`)
- `/api/auth` — Register (`customer` role only), login, logout, current profile (`/me`)
- `/api/store` — Public medicine catalog, synced Favorites & Wishlist, FEFO customer checkout (`/orders`), promo validation (`PHARMA20`), and customer order history
- `/api/medicines`, `/api/categories` — Formulary catalog CRUD and low-stock filtering
- `/api/batches` — Lot-level batch management, active FEFO queues, expiry status filters
- `/api/purchases` — Multi-item supplier purchase ingestion with duplicate-batch checks & inventory reconciliation
- `/api/sales` — Admin POS billing with atomic FEFO stock deduction (`with_for_update()` locking) & invoice lookup
- `/api/inventory` — Inventory valuation summary and immutable `stock_movements` audit ledger
- `/api/alerts` — Configurable shelf-life & low-stock alert scanner without duplicate active rows + alert resolution
- `/api/reports` — Reconciled sales/purchase analytics, fast/slow velocity, supplier performance, and 4 CSV export endpoints
- `/api/users` — Admin user & customer account directory
- `/api/health`, `/db-health` — Service & MySQL connectivity probes

---

## Local Setup

### Prerequisites
- Python 3.11+ or 3.13+
- MySQL 8.0 running on `localhost:3306`

```powershell
python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
# Update DB_PASSWORD and SECRET_KEY in .env
.\venv\Scripts\python.exe seed_db.py
.\venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

### Automated E2E Verification Suite
```powershell
.\venv\Scripts\python.exe tests/test_pharmacare_e2e.py
```

---

## Free Cloud Deployment (TiDB Cloud + Render)

1. **Create Free Cloud DB on [TiDB Cloud](https://tidbcloud.com)**:
   - Provision a free **Starter** MySQL-compatible cluster and copy `HOST`, `PORT` (`4000`), `USER`, and `PASSWORD`.
2. **Deploy Web Service on [Render](https://render.com)**:
   - Connect **`anupoju-meghana07/pharmacy-backend`** (uses [render.yaml](./render.yaml) and [Procfile](./Procfile)).
   - Set environment variables:
     - `DB_HOST` = `<TiDB host>`
     - `DB_PORT` = `4000`
     - `DB_USER` = `<TiDB username>`
     - `DB_PASSWORD` = `<TiDB password>`
     - `DB_NAME` = `pharmacare_db`
     - `DB_SSL` = `true`
     - `SECRET_KEY` = `<secure random secret>`
     - `ADMIN_EMAIL` = `anupojumeghana07@gmail.com`
     - `CORS_ORIGINS` = `https://<your-frontend>.vercel.app`
   - Startup automatically runs `python seed_db.py` (creates schema and initial seed records if empty) before launching Uvicorn on `$PORT`.
