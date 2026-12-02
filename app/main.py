import os
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from app.database import test_db_connection
from app.routers import (
    auth_router,
    store_router,
    medicines_router,
    categories_router,
    batches_router,
    suppliers_router,
    purchases_router,
    sales_router,
    inventory_router,
    alerts_router,
    reports_router,
    users_router,
)

app = FastAPI(
    title="PharmaCare E-Commerce & Enterprise Inventory API",
    description=(
        "Unified FastAPI + MySQL backend powering the PharmaCare customer storefront "
        "(catalog, favorites, wishlist, FEFO checkout, order history) and Meghana's "
        "exclusive Admin Inventory & Expiry Management System."
    ),
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

default_origins = [
    "http://localhost",
    "http://localhost:80",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:3000",
]
env_origins = os.getenv("CORS_ORIGINS", "").split(",")
origins = list(set([o.strip().rstrip("/") for o in default_origins + env_origins if o.strip()]))
origin_regex = os.getenv(
    "CORS_ORIGIN_REGEX",
    r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+)(:\d+)?$",
).strip() or None

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "detail": "Database constraint violation. Ensure unique values and valid foreign keys.",
            "error_type": "IntegrityError",
            "path": request.url.path
        }
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "An internal database error occurred. Transaction was rolled back.",
            "error_type": "DatabaseError",
            "path": request.url.path
        }
    )


@app.get("/", tags=["System"])
def home():
    return {
        "app": "PharmaCare Storefront & Admin Inventory System",
        "status": "online",
        "version": "2.0.0",
        "documentation": "/docs"
    }


@app.get("/api/health", tags=["System"])
def api_health():
    return {"status": "online", "app": "PharmaCare API", "version": "2.0.0"}


@app.get("/db-health", tags=["System"])
def database_health():
    try:
        test_db_connection()
        return {
            "status": "healthy",
            "database": os.getenv("DB_NAME", "pharmacare_db"),
            "host": os.getenv("DB_HOST", "localhost"),
            "message": "MySQL database connection successfully established!"
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"MySQL connection error: {str(e)}")


app.include_router(auth_router)
app.include_router(store_router)
app.include_router(medicines_router)
app.include_router(categories_router)
app.include_router(batches_router)
app.include_router(suppliers_router)
app.include_router(purchases_router)
app.include_router(sales_router)
app.include_router(inventory_router)
app.include_router(alerts_router)
app.include_router(reports_router)
app.include_router(users_router)
