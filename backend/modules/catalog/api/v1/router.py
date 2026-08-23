from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from core.database import get_db
from modules.catalog.domain.models import Product, ProductBarcode, ProductCategory
from modules.catalog.application import image_service
from modules.suppliers.domain.models import Supplier
from modules.inventory.domain.models import StockMovement, Batch
from modules.sales.domain.models import SaleItem
from modules.iam.api.v1.router import RoleChecker, get_current_user
from modules.iam.domain.models import User, UserRole
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter(prefix="/products", tags=["Catalog"])


# --- Categories ---

class CategoryBase(BaseModel):
    name: str
    description: str | None = None
    is_active: bool = True

class CategoryCreate(CategoryBase):
    pass

class CategoryUpdate(CategoryBase):
    pass

class CategoryRead(CategoryBase):
    id: int
    class Config:
        from_attributes = True


@router.get("/categories", response_model=List[CategoryRead], dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.EMPLOYEE]))])
async def list_categories(is_active: bool | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(ProductCategory).order_by(ProductCategory.name)
    if is_active is not None:
        stmt = stmt.where(ProductCategory.is_active == is_active)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/categories", response_model=CategoryRead, status_code=201, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def create_category(payload: CategoryCreate, db: AsyncSession = Depends(get_db)):
    cat = ProductCategory(name=payload.name, description=payload.description, is_active=payload.is_active)
    db.add(cat)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Category name already exists")
    await db.refresh(cat)
    return cat


@router.get("/categories/{category_id}", response_model=CategoryRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.EMPLOYEE]))])
async def get_category(category_id: int, db: AsyncSession = Depends(get_db)):
    cat = await db.get(ProductCategory, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    return cat


@router.put("/categories/{category_id}", response_model=CategoryRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def update_category(category_id: int, payload: CategoryUpdate, db: AsyncSession = Depends(get_db)):
    cat = await db.get(ProductCategory, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    cat.name = payload.name
    cat.description = payload.description
    cat.is_active = payload.is_active
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Category name already exists")
    await db.refresh(cat)
    return cat


@router.delete("/categories/{category_id}", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def delete_category(category_id: int, db: AsyncSession = Depends(get_db)):
    """Hard delete category. Blocks if any product is assigned to it."""
    cat = await db.get(ProductCategory, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")

    from sqlalchemy import text
    in_use = (await db.execute(
        text("SELECT COUNT(*) FROM product_category_association WHERE category_id = :cid"),
        {"cid": category_id},
    )).scalar() or 0

    if in_use > 0:
        raise HTTPException(
            status_code=409,
            detail={
                "message": f"Cannot delete: category is assigned to {in_use} product(s). Unassign it first.",
                "references": {"products": in_use},
            },
        )

    await db.delete(cat)
    await db.commit()
    return {"status": "deleted", "category_id": category_id}


# --- Products ---

class ProductCreate(BaseModel):
    name: str
    sku: str
    description: str | None = None
    price: float = 0.0
    cost_price: float | None = 0.0
    cost_components: List[dict] = [] # List of {category_id: int, value: float}

    track_expiry: bool = False
    is_batch_tracked: bool = False
    is_inventory_tracked: bool | None = True
    min_stock_level: float | None = 10.0
    unit_of_measure: str | None = "unit"
    product_type: str | None = "unitary"
    measurement_value: float | None = None
    measurement_unit: str | None = None
    supplier_ids: List[int] = []
    category_ids: List[int] = []

class BarcodeRead(BaseModel):
    barcode: str
    class Config:
        from_attributes = True

class SupplierRead(BaseModel):
    id: int
    name: str
    class Config:
        from_attributes = True

class CostCategoryRead(BaseModel):
    id: int
    name: str
    default_type: str
    class Config:
        from_attributes = True

class CostComponentRead(BaseModel):
    id: int
    cost_category_id: int
    value: float
    category: Optional[CostCategoryRead] = None
    class Config:
        from_attributes = True

class ProductRead(ProductCreate):
    id: int
    barcodes: list[BarcodeRead] = []
    suppliers: list[SupplierRead] = []
    cost_components: list[CostComponentRead] = []
    categories: list[CategoryRead] = []
    image_url: str | None = None

    class Config:
        from_attributes = True


def _attach_url(p: Product) -> Product:
    """Compute and attach the public image URL so Pydantic picks it up."""
    p.image_url = image_service.to_url(p.image_path)
    return p


@router.post("/", response_model=ProductRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def create_product(product: ProductCreate, db: AsyncSession = Depends(get_db)):
    data = product.model_dump()
    supplier_ids = data.pop("supplier_ids", [])
    category_ids = data.pop("category_ids", [])
    cost_components_data = data.pop("cost_components", [])

    db_product = Product(**data)

    if supplier_ids:
        stmt = select(Supplier).where(Supplier.id.in_(supplier_ids))
        result = await db.execute(stmt)
        suppliers = result.scalars().all()
        db_product.suppliers = list(suppliers)

    if category_ids:
        stmt = select(ProductCategory).where(ProductCategory.id.in_(category_ids))
        result = await db.execute(stmt)
        categories = result.scalars().all()
        db_product.categories = list(categories)

    db.add(db_product)
    await db.flush() # Get ID

    # Save Cost Components
    from modules.finance.domain.models import ProductCostComponent
    for comp in cost_components_data:
        db.add(ProductCostComponent(
            product_id=db_product.id,
            cost_category_id=comp['category_id'],
            value=comp['value']
        ))

    db.add(db_product)
    try:
        await db.commit()
        await db.refresh(db_product)
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Product usually already exists or duplicate SKU")
    return _attach_url(db_product)

@router.get("/", response_model=list[ProductRead], dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.EMPLOYEE]))])
async def list_products(skip: int = 0, limit: int = 100, category_id: int | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(Product)
    if category_id is not None:
        stmt = stmt.where(Product.categories.any(ProductCategory.id == category_id))
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return [_attach_url(p) for p in result.scalars().all()]

@router.get("/{product_id}", response_model=ProductRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.EMPLOYEE]))])
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return _attach_url(product)

@router.put("/{product_id}", response_model=ProductRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def update_product(product_id: int, product_data: ProductCreate, db: AsyncSession = Depends(get_db)):
    db_product = await db.get(Product, product_id)
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")

    data = product_data.model_dump()
    supplier_ids = data.pop("supplier_ids", None) # Optional update
    category_ids = data.pop("category_ids", None)
    data.pop("cost_components", None)

    for key, value in data.items():
        setattr(db_product, key, value)

    if supplier_ids is not None:
        stmt = select(Supplier).where(Supplier.id.in_(supplier_ids))
        result = await db.execute(stmt)
        suppliers = result.scalars().all()
        db_product.suppliers = list(suppliers)

    if category_ids is not None:
        stmt = select(ProductCategory).where(ProductCategory.id.in_(category_ids))
        result = await db.execute(stmt)
        categories = result.scalars().all()
        db_product.categories = list(categories)

    try:
        await db.commit()
        await db.refresh(db_product)
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Error updating product. Check for duplicate SKU.")

    return _attach_url(db_product)

@router.delete("/{product_id}", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def delete_product(product_id: int, db: AsyncSession = Depends(get_db)):
    """Hard delete product. Blocks if it has stock movements or sale items.
    Cascades child entities (Barcode, Batch, ProductCostComponent, M2M, PickScanEvent)."""
    db_product = await db.get(Product, product_id)
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Block if there are strong refs (transactional history)
    stock_count = (await db.execute(
        select(func.count(StockMovement.id)).where(StockMovement.product_id == product_id)
    )).scalar() or 0
    sale_count = (await db.execute(
        select(func.count(SaleItem.id)).where(SaleItem.product_id == product_id)
    )).scalar() or 0

    if stock_count + sale_count > 0:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Cannot delete: product has historical references.",
                "references": {"stock_movements": stock_count, "sale_items": sale_count},
            },
        )

    # Cascade delete child entities (no historical impact)
    from modules.finance.domain.models import ProductCostComponent
    from modules.picking.domain.models import PickScanEvent
    from sqlalchemy import delete as sa_delete, text

    await db.execute(sa_delete(ProductBarcode).where(ProductBarcode.product_id == product_id))
    await db.execute(sa_delete(Batch).where(Batch.product_id == product_id))
    await db.execute(sa_delete(ProductCostComponent).where(ProductCostComponent.product_id == product_id))
    await db.execute(sa_delete(PickScanEvent).where(PickScanEvent.product_id == product_id))
    await db.execute(text("DELETE FROM product_supplier_association WHERE product_id = :pid"), {"pid": product_id})
    await db.execute(text("DELETE FROM product_category_association WHERE product_id = :pid"), {"pid": product_id})

    image_to_delete = db_product.image_path

    try:
        await db.delete(db_product)
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Unexpected error deleting product: {e}")

    await image_service.delete_image(image_to_delete)
    return {"status": "deleted", "product_id": product_id}


# --- Product image upload ---

@router.post("/{product_id}/image", response_model=ProductRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def upload_product_image(product_id: int, file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    db_product = await db.get(Product, product_id)
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")

    content = await image_service.validate_and_process(file)
    new_path = await image_service.save_image(content)

    old_path = db_product.image_path
    db_product.image_path = new_path
    await db.commit()
    await db.refresh(db_product)

    if old_path and old_path != new_path:
        await image_service.delete_image(old_path)

    return _attach_url(db_product)


@router.delete("/{product_id}/image", response_model=ProductRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def delete_product_image(product_id: int, db: AsyncSession = Depends(get_db)):
    db_product = await db.get(Product, product_id)
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")

    old_path = db_product.image_path
    db_product.image_path = None
    await db.commit()
    await db.refresh(db_product)

    await image_service.delete_image(old_path)
    return _attach_url(db_product)


class BarcodeCreate(BaseModel):
    barcode: str

@router.post("/{product_id}/barcodes", response_model=BarcodeCreate, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def add_barcode(product_id: int, data: BarcodeCreate, db: AsyncSession = Depends(get_db)):
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # Check if barcode exists
    existing = await db.execute(select(ProductBarcode).where(ProductBarcode.barcode == data.barcode))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Barcode already assigned")

    new_barcode = ProductBarcode(product_id=product_id, barcode=data.barcode)
    db.add(new_barcode)
    await db.commit()
    return data


@router.delete("/{product_id}/barcodes/{barcode_id}", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def delete_barcode(product_id: int, barcode_id: int, db: AsyncSession = Depends(get_db)):
    """Delete a single ProductBarcode. Terminal entity, hard delete is safe."""
    barcode = await db.get(ProductBarcode, barcode_id)
    if not barcode or barcode.product_id != product_id:
        raise HTTPException(status_code=404, detail="Barcode not found for this product")
    await db.delete(barcode)
    await db.commit()
    return {"status": "deleted", "barcode_id": barcode_id}
