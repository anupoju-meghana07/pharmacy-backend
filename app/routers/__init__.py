from app.routers.auth import router as auth_router
from app.routers.store import router as store_router
from app.routers.medicines import router as medicines_router
from app.routers.categories import router as categories_router
from app.routers.batches import router as batches_router
from app.routers.suppliers import router as suppliers_router
from app.routers.purchases import router as purchases_router
from app.routers.sales import router as sales_router
from app.routers.inventory import router as inventory_router
from app.routers.alerts import router as alerts_router
from app.routers.reports import router as reports_router
from app.routers.users import router as users_router

__all__ = [
    "auth_router",
    "store_router",
    "medicines_router",
    "categories_router",
    "batches_router",
    "suppliers_router",
    "purchases_router",
    "sales_router",
    "inventory_router",
    "alerts_router",
    "reports_router",
    "users_router",
]
