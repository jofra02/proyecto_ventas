from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from core.database import get_db
from modules.inventory.application.service import StockService
from modules.inventory.domain.models import Warehouse, StockMovement, Batch, StockMovementType
from modules.catalog.domain.models import Product
from pydantic import BaseModel
from datetime import datetime
from modules.iam.api.v1.router import RoleChecker, get_current_user
from modules.iam.domain.models import User, UserRole

router = APIRouter(prefix="/inventory", tags=["Inventory"])

class WarehouseCreate(BaseModel):
    name: str
    is_default: bool = False

class ReceiveStock(BaseModel):
    product_id: int
    warehouse_id: int
    qty: float
    expiry_date: datetime | None = None

# Removed duplicate imports

@router.post("/warehouses", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def create_warehouse(warehouse: WarehouseCreate, db: AsyncSession = Depends(get_db)):
    db_wh = Warehouse(**warehouse.model_dump())
    db.add(db_wh)
    await db.commit()
    await db.refresh(db_wh)
    return db_wh


@router.delete("/warehouses/{warehouse_id}", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def delete_warehouse(warehouse_id: int, db: AsyncSession = Depends(get_db)):
    """Hard delete warehouse. Blocks the default one and any with movements/sales."""
    from sqlalchemy import func as sql_func
    from modules.sales.domain.models import Sale

    wh = await db.get(Warehouse, warehouse_id)
    if not wh:
        raise HTTPException(status_code=404, detail="Warehouse not found")
    if wh.is_default:
        raise HTTPException(status_code=403, detail="Cannot delete the default warehouse")

    movement_count = (await db.execute(
        select(sql_func.count(StockMovement.id)).where(StockMovement.warehouse_id == warehouse_id)
    )).scalar() or 0
    sale_count = (await db.execute(
        select(sql_func.count(Sale.id)).where(Sale.warehouse_id == warehouse_id)
    )).scalar() or 0

    if movement_count + sale_count > 0:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Cannot delete: warehouse has movements or sales.",
                "references": {"stock_movements": movement_count, "sales": sale_count},
            },
        )

    await db.delete(wh)
    await db.commit()
    return {"status": "deleted", "warehouse_id": warehouse_id}

@router.post("/receive", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def receive_stock(data: ReceiveStock, db: AsyncSession = Depends(get_db)):
    service = StockService(db)
    movement = await service.receive_item(
        product_id=data.product_id,
        warehouse_id=data.warehouse_id,
        qty=data.qty,
        expiry_date=data.expiry_date,
    )
    await db.commit()
    return {"status": "received", "movement_id": movement.id}

class BatchReceiveItem(BaseModel):
    product_id: int
    qty: float
    supplier_id: int | None = None # Per-item supplier override
    expiry_date: datetime | None = None

class BatchReceiveRequest(BaseModel):
    warehouse_id: int
    supplier_id: int | None = None # Default for batch
    items: list[BatchReceiveItem]

@router.post("/receive-batch", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def receive_stock_batch(data: BatchReceiveRequest, db: AsyncSession = Depends(get_db)):
    service = StockService(db)
    movements = await service.receive_batch(
        warehouse_id=data.warehouse_id,
        items=data.items,
        default_supplier_id=data.supplier_id,
    )
    await db.commit()
    return {"status": "batch_received", "count": len(movements)}

class StockAdjustment(BaseModel):
    product_id: int
    warehouse_id: int
    qty: float # Positive to add, Negative to remove
    reason: str | None = None

@router.post("/adjust", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def adjust_stock(data: StockAdjustment, db: AsyncSession = Depends(get_db)):
    product = await db.get(Product, data.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    movement = StockMovement(
        product_id=data.product_id,
        warehouse_id=data.warehouse_id,
        qty=data.qty, # Can be negative
        type=StockMovementType.ADJUST.value,
        reference_id=data.reason
    )
    db.add(movement)
    await db.commit()
    return {"status": "adjusted", "movement_id": movement.id}

from sqlalchemy import func, case

class StockLevel(BaseModel):
    product_id: int
    name: str
    sku: str
    quantity: float
    product_type: str | None = "unitary"
    measurement_value: float | None = None
    unit_of_measure: str | None = "unit"

@router.get("/stock", response_model=list[StockLevel], dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def get_stock_levels(db: AsyncSession = Depends(get_db)):
    # Calculate stock: IN + ADJUST (if pos) - OUT - COMMIT
    # Note: We assume ADJUST is strict. If ADJUST is signed in DB it's easier, but here we might need logic. 
    # For now, let's assuming ADJUST is strictly adding, and maybe we have ADJUST_OUT?
    # Simple version: Sum all movements where type IN, subtract OUT/COMMIT.
    
    # We need to Outer Join Product with Movements
    stmt = select(
        Product.id,
        Product.name,
        Product.sku,
        Product.product_type,
        Product.measurement_value,
        Product.unit_of_measure,
        func.coalesce(func.sum(
            case(
                (StockMovement.type == "IN", StockMovement.qty),
                (StockMovement.type == "ADJUST", StockMovement.qty),
                (StockMovement.type == "OUT", -StockMovement.qty),
                (StockMovement.type == "COMMIT", -StockMovement.qty),
                else_=0
            )
        ), 0).label("quantity")
    ).outerjoin(StockMovement, Product.id == StockMovement.product_id).group_by(Product.id)

    result = await db.execute(stmt)
    rows = result.all()
    
    return [
        StockLevel(
            product_id=r.id, 
            name=r.name, 
            sku=r.sku, 
            quantity=r.quantity,
            product_type=r.product_type,
            measurement_value=r.measurement_value,
            unit_of_measure=r.unit_of_measure
        )
        for r in rows
    ]

@router.get("/alerts/low-stock", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def get_low_stock_alerts(db: AsyncSession = Depends(get_db)):
    """
    Returns products where current stock is below or equal to the minimum stock level.
    """
    # Reuse similar logic to check stock, but filter by min_stock_level
    stmt = select(
        Product.id,
        Product.name,
        Product.sku,
        func.coalesce(Product.min_stock_level, 10.0).label("min_stock_level"),
        func.coalesce(func.sum(
             case(
                (StockMovement.type == "IN", StockMovement.qty),
                (StockMovement.type == "ADJUST", StockMovement.qty), 
                (StockMovement.type == "OUT", -StockMovement.qty),
                (StockMovement.type == "COMMIT", -StockMovement.qty),
                else_=0
            )           
        ), 0).label("quantity")
    ).outerjoin(StockMovement, Product.id == StockMovement.product_id)\
     .group_by(Product.id)\
     .having(func.coalesce(func.sum(
             case(
                (StockMovement.type == "IN", StockMovement.qty),
                (StockMovement.type == "ADJUST", StockMovement.qty), 
                (StockMovement.type == "OUT", -StockMovement.qty),
                (StockMovement.type == "COMMIT", -StockMovement.qty),
                else_=0
            )           
        ), 0) <= func.coalesce(Product.min_stock_level, 10.0))

    result = await db.execute(stmt)
    rows = result.all()

    return [
        {"product_id": r.id, "name": r.name, "sku": r.sku, "quantity": r.quantity, "min_level": r.min_stock_level}
        for r in rows
    ]

@router.get("/alerts/negative-stock", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def get_negative_stock_alerts(db: AsyncSession = Depends(get_db)):
    """Returns products where calculated qty < 0."""
    stmt = select(
        Product.id,
        Product.name,
        Product.sku,
        func.coalesce(func.sum(
            case(
                (StockMovement.type == "IN", StockMovement.qty),
                (StockMovement.type == "ADJUST", StockMovement.qty),
                (StockMovement.type == "OUT", -StockMovement.qty),
                (StockMovement.type == "COMMIT", -StockMovement.qty),
                else_=0
            )
        ), 0).label("quantity")
    ).outerjoin(StockMovement, Product.id == StockMovement.product_id)\
     .group_by(Product.id)\
     .having(func.coalesce(func.sum(
            case(
                (StockMovement.type == "IN", StockMovement.qty),
                (StockMovement.type == "ADJUST", StockMovement.qty),
                (StockMovement.type == "OUT", -StockMovement.qty),
                (StockMovement.type == "COMMIT", -StockMovement.qty),
                else_=0
            )
        ), 0) < 0)

    result = await db.execute(stmt)
    rows = result.all()

    return [
        {"product_id": r.id, "name": r.name, "sku": r.sku, "quantity": r.quantity}
        for r in rows
    ]

@router.get("/stock/{product_id}/details", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def get_product_stock_details(product_id: int, db: AsyncSession = Depends(get_db)):
    """Returns a breakdown of stock by Supplier (with batch info) for a given product."""
    service = StockService(db)
    return await service.get_stock_breakdown_by_supplier(product_id)

from datetime import timedelta

@router.get("/expiring-soon", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def get_expiring_batches(days: int = 7, db: AsyncSession = Depends(get_db)):
    """
    Returns batches that have an expiry date within the next `days` or are already expired.
    """
    now = datetime.utcnow()
    threshold = now + timedelta(days=days)
    
    # Find batches with expiry dates <= threshold
    stmt = select(Batch).where(
        Batch.expiry_date != None,
        Batch.expiry_date <= threshold
    ).order_by(Batch.expiry_date.asc())
    
    result = await db.execute(stmt)
    batches = result.scalars().all()
    
    expiring = []
    for b in batches:
        # Get the product info
        product = await db.get(Product, b.product_id)
        if not product:
            continue
        
        # Calculate remaining stock for this batch
        stock_stmt = select(
            func.sum(
                case(
                    (StockMovement.type == "IN", StockMovement.qty),
                    (StockMovement.type == "ADJUST", StockMovement.qty),
                    (StockMovement.type == "OUT", -StockMovement.qty),
                    (StockMovement.type == "COMMIT", -StockMovement.qty),
                    else_=0
                )
            ).label("qty")
        ).where(StockMovement.batch_id == b.id)
        
        stock_result = await db.execute(stock_stmt)
        qty = stock_result.scalar() or 0
        
        if qty <= 0:
            continue  # Skip depleted batches
            
        is_expired = b.expiry_date < now
        days_until = (b.expiry_date - now).days if not is_expired else 0
        
        expiring.append({
            "batch_id": b.id,
            "product_id": b.product_id,
            "product_name": product.name,
            "sku": b.sku,
            "expiry_date": b.expiry_date.isoformat(),
            "quantity": qty,
            "is_expired": is_expired,
            "days_until_expiry": days_until
        })
    
    return expiring
