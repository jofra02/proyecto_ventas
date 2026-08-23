import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from core.config import get_settings
from app.module_registry import registry
from contextlib import asynccontextmanager
from core.database import SessionLocal
from sqlalchemy import select
from core.errors import AppError, app_error_handler, generic_error_handler
from core.logging import setup_logging, TraceMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Seed defaults
    try:
        from modules.inventory.domain.models import Warehouse
        async with SessionLocal() as db:
            stmt = select(Warehouse).where(Warehouse.id == 1)
            result = await db.execute(stmt)
            if not result.scalars().first():
                new_wh = Warehouse(id=1, name="Almacén Principal", is_default=True)
                db.add(new_wh)
                await db.commit()
                print("--- Seeded Default Warehouse (ID=1) ---")
    except Exception as e:
        print(f"Failed to seed db: {e}")

    yield
    # Shutdown logic if any

settings = get_settings()
setup_logging()

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        lifespan=lifespan
    )

    # Error handlers
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(Exception, generic_error_handler)

    # Middleware (order matters: last added = first executed)
    from fastapi.middleware.cors import CORSMiddleware

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(TraceMiddleware)

    # Register modules — each manifest declares its router (or None for internal-only modules).
    # registry.include_routers() mounts them once below.
    from modules.catalog import manifest as catalog_manifest
    from modules.inventory import manifest as inventory_manifest
    from modules.sales import manifest as sales_manifest
    from modules.invoicing import manifest as invoicing_manifest
    from modules.customers import manifest as customers_manifest
    from modules.accounts_receivable import manifest as ar_manifest
    from modules.picking import manifest as picking_manifest
    from modules.iam import manifest as iam_manifest
    from modules.suppliers import manifest as suppliers_manifest
    from modules.finance import manifest as finance_manifest
    from modules.admin import manifest as admin_manifest
    from modules.printing import manifest as printing_manifest

    registry.register_module(catalog_manifest.module)
    registry.register_module(inventory_manifest.module)
    registry.register_module(sales_manifest.module)
    registry.register_module(invoicing_manifest.module)
    registry.register_module(customers_manifest.module)
    registry.register_module(ar_manifest.module)
    registry.register_module(picking_manifest.module)
    registry.register_module(iam_manifest.module)
    registry.register_module(suppliers_manifest.module)
    registry.register_module(finance_manifest.module)
    registry.register_module(admin_manifest.module)
    registry.register_module(printing_manifest.module)

    registry.include_routers(app, prefix=settings.API_V1_STR)

    # Static files (uploaded product images, etc.)
    try:
        os.makedirs(os.path.join(settings.UPLOAD_PATH, "products"), exist_ok=True)
    except OSError as exc:
        print(f"Warning: could not create upload directory {settings.UPLOAD_PATH}: {exc}")
    app.mount(
        settings.STATIC_URL_PREFIX,
        StaticFiles(directory=settings.UPLOAD_PATH, check_dir=False),
        name="static",
    )

    @app.get("/health")
    async def health_check():
        return {"status": "ok", "app": settings.PROJECT_NAME}

    return app

app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
