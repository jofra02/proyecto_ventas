from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
from core.database import get_db
from modules.suppliers.domain.models import Supplier
from modules.inventory.domain.models import StockMovement
from modules.iam.api.v1.router import RoleChecker
from modules.iam.domain.models import UserRole
from pydantic import BaseModel
import json

router = APIRouter(prefix="/suppliers", tags=["Suppliers"])

_SUPPLIER_ROLES = [UserRole.ADMIN, UserRole.SUPERVISOR]

class SupplierCreate(BaseModel):
    name: str
    contact_name: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    payment_method: str = "CASH"
    payment_details: dict = {} # Client sends dict, we store string

class SupplierUpdate(BaseModel):
    name: str | None = None
    contact_name: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    payment_method: str | None = None
    payment_details: dict | None = None

class SupplierRead(BaseModel):
    id: int
    name: str
    contact_name: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    payment_method: str | None = None
    payment_details: dict = {}

    class Config:
        from_attributes = True

@router.get("/", response_model=list[SupplierRead], dependencies=[Depends(RoleChecker(_SUPPLIER_ROLES))])
async def list_suppliers(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Supplier).offset(skip).limit(limit))
    suppliers = result.scalars().all()
    
    # Convert stored JSON string back to dict for response
    response = []
    for s in suppliers:
        details = {}
        if s.payment_details:
            try:
                details = json.loads(s.payment_details)
            except:
                details = {}
        
        response.append(SupplierRead(
            id=s.id,
            name=s.name,
            contact_name=s.contact_name,
            email=s.email,
            phone=s.phone,
            address=s.address,
            payment_method=s.payment_method,
            payment_details=details
        ))
    return response

@router.post("/", response_model=SupplierRead, dependencies=[Depends(RoleChecker(_SUPPLIER_ROLES))])
async def create_supplier(supplier: SupplierCreate, db: AsyncSession = Depends(get_db)):
    db_supplier = Supplier(
        name=supplier.name,
        contact_name=supplier.contact_name,
        email=supplier.email,
        phone=supplier.phone,
        address=supplier.address,
        payment_method=supplier.payment_method,
        payment_details=json.dumps(supplier.payment_details) # Store as string
    )
    db.add(db_supplier)
    await db.commit()
    await db.refresh(db_supplier)
    
    return SupplierRead(
        id=db_supplier.id,
        name=db_supplier.name,
        contact_name=db_supplier.contact_name,
        email=db_supplier.email,
        phone=db_supplier.phone,
        address=db_supplier.address,
        payment_method=db_supplier.payment_method,
        payment_details=supplier.payment_details
    )

@router.delete("/{supplier_id}", dependencies=[Depends(RoleChecker(_SUPPLIER_ROLES))])
async def delete_supplier(supplier_id: int, db: AsyncSession = Depends(get_db)):
    """Hard delete a supplier. Blocks if associated with products via M2M.
    For stock movements: nullifies supplier_id but preserves supplier_name snapshot."""
    supplier = await db.get(Supplier, supplier_id)
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    # Block if there are products associated via M2M
    products_count = (await db.execute(
        text("SELECT COUNT(*) FROM product_supplier_association WHERE supplier_id = :sid"),
        {"sid": supplier_id},
    )).scalar() or 0

    if products_count > 0:
        raise HTTPException(
            status_code=409,
            detail={
                "message": f"Cannot delete: supplier is associated with {products_count} product(s). Remove the association from each product first.",
                "references": {"products_associated": products_count},
            },
        )

    # Nullify supplier_id in stock_movements (supplier_name snapshot remains)
    await db.execute(
        text("UPDATE stock_movements SET supplier_id = NULL WHERE supplier_id = :sid"),
        {"sid": supplier_id},
    )

    await db.delete(supplier)
    await db.commit()
    return {"status": "deleted", "supplier_id": supplier_id}


@router.put("/{supplier_id}", response_model=SupplierRead, dependencies=[Depends(RoleChecker(_SUPPLIER_ROLES))])
async def update_supplier(supplier_id: int, supplier_update: SupplierUpdate, db: AsyncSession = Depends(get_db)):
    db_supplier = await db.get(Supplier, supplier_id)
    if not db_supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")
    
    update_data = supplier_update.model_dump(exclude_unset=True)
    
    # helper for JSON
    if 'payment_details' in update_data:
        update_data['payment_details'] = json.dumps(update_data['payment_details'])
        
    for key, value in update_data.items():
        setattr(db_supplier, key, value)
        
    await db.commit()
    await db.refresh(db_supplier)
    
    details = {}
    if db_supplier.payment_details:
        try:
            details = json.loads(db_supplier.payment_details)
        except:
            details = {}

    return SupplierRead(
        id=db_supplier.id,
        name=db_supplier.name,
        contact_name=db_supplier.contact_name,
        email=db_supplier.email,
        phone=db_supplier.phone,
        address=db_supplier.address,
        payment_method=db_supplier.payment_method,
        payment_details=details
    )
