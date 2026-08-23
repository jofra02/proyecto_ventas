from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from core.database import get_db
from modules.finance.domain.models import CostCategory, CostCalculationType, Payment, PaymentAllocation, ProductCostComponent
from modules.accounts_receivable.domain.models import CustomerLedger
from pydantic import BaseModel
from typing import List
from modules.iam.api.v1.router import RoleChecker
from modules.iam.domain.models import UserRole
from modules.accounts_receivable.application.service import AccountService
from modules.customers.domain.models import Customer

router = APIRouter(prefix="/finance", tags=["Finance"])

class CostCategoryCreate(BaseModel):
    name: str
    description: str | None = None
    default_type: CostCalculationType = CostCalculationType.FIXED_AMOUNT

class CostCategoryRead(CostCategoryCreate):
    id: int
    is_active: bool
    class Config:
        from_attributes = True

@router.post("/categories/", response_model=CostCategoryRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def create_category(category: CostCategoryCreate, db: AsyncSession = Depends(get_db)):
    db_cat = CostCategory(
        name=category.name,
        description=category.description,
        default_type=category.default_type
    )
    db.add(db_cat)
    await db.commit()
    await db.refresh(db_cat)
    return db_cat

@router.get("/categories/", response_model=List[CostCategoryRead], dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def list_categories(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(CostCategory).where(CostCategory.is_active == True))
    return result.scalars().all()

@router.delete("/categories/{category_id}", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def delete_category(category_id: int, db: AsyncSession = Depends(get_db)):
    """Hard delete cost category. Blocks if any product uses it as a cost component."""
    cat = await db.get(CostCategory, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")

    components_count = (await db.execute(
        select(func.count(ProductCostComponent.id)).where(ProductCostComponent.cost_category_id == category_id)
    )).scalar() or 0

    if components_count > 0:
        raise HTTPException(
            status_code=409,
            detail={
                "message": f"Cannot delete: category is used as a cost component on {components_count} product(s). Unassign it from each product first (Product → Costs).",
                "references": {"products_with_component": components_count},
            },
        )

    await db.delete(cat)
    await db.commit()
    return {"status": "deleted", "category_id": category_id}


@router.put("/categories/{category_id}", response_model=CostCategoryRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def update_category(category_id: int, data: CostCategoryCreate, db: AsyncSession = Depends(get_db)):
    cat = await db.get(CostCategory, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    cat.name = data.name
    cat.description = data.description
    cat.default_type = data.default_type
    await db.commit()
    await db.refresh(cat)
    return cat

# --- Payments Section ---

class PaymentCreate(BaseModel):
    customer_id: int | None = None
    amount: float
    method: str = "cash"
    idempotency_key: str | None = None

@router.post("/payments/", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def create_payment(data: PaymentCreate, db: AsyncSession = Depends(get_db)):
    # 1. Check Idempotency (Simple check)
    if data.idempotency_key:
        existing = await db.execute(select(Payment).where(Payment.idempotency_key == data.idempotency_key))
        if existing.scalar_one_or_none():
             raise HTTPException(status_code=409, detail="Payment already processed (Idempotency Key)")

    # 2. Check Customer (Only if provided)
    if data.customer_id:
        customer = await db.get(Customer, data.customer_id)
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")

    # 3. Create Payment
    payment = Payment(**data.model_dump())
    db.add(payment)
    await db.flush()

    # 4. Post to Ledger (Only if customer is present)
    if payment.customer_id:
        account_service = AccountService(db)
        await account_service.posting_payment(
            customer_id=payment.customer_id,
            amount=payment.amount,
            payment_id=payment.id
        )

    await db.commit()
    await db.refresh(payment)
    return payment

@router.get("/payments/", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def list_payments(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    stmt = select(Payment).order_by(Payment.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()

class AllocationCreate(BaseModel):
    document_id: int
    amount: float

@router.post("/payments/{payment_id}/allocate", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def allocate_payment(payment_id: int, data: AllocationCreate, db: AsyncSession = Depends(get_db)):
    payment = await db.get(Payment, payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    allocation = PaymentAllocation(
        payment_id=payment_id,
        document_id=data.document_id,
        amount=data.amount
    )
    db.add(allocation)
    await db.commit()
    await db.refresh(allocation)
    return allocation

@router.get("/payments/{payment_id}/allocations", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def list_allocations(payment_id: int, db: AsyncSession = Depends(get_db)):
    stmt = select(PaymentAllocation).where(PaymentAllocation.payment_id == payment_id)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.delete("/payments/{payment_id}", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def delete_payment(payment_id: int, db: AsyncSession = Depends(get_db)):
    """Hard delete payment. Blocks if it has allocations or ledger entries."""
    payment = await db.get(Payment, payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    alloc_count = (await db.execute(
        select(func.count(PaymentAllocation.id)).where(PaymentAllocation.payment_id == payment_id)
    )).scalar() or 0
    ledger_count = (await db.execute(
        select(func.count(CustomerLedger.id)).where(CustomerLedger.reference_id == f"PAY-{payment_id}")
    )).scalar() or 0

    if alloc_count + ledger_count > 0:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Cannot delete: payment has allocations or ledger entries.",
                "references": {"allocations": alloc_count, "ledger_entries": ledger_count},
            },
        )

    await db.delete(payment)
    await db.commit()
    return {"status": "deleted", "payment_id": payment_id}
