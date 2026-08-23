from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from core.database import get_db
from core.validators import validate_tax_id, TaxIdValidationError
from modules.customers.domain.models import Customer
from modules.sales.domain.models import Sale
from modules.accounts_receivable.domain.models import CustomerLedger
from modules.finance.domain.models import Payment
from modules.iam.api.v1.router import RoleChecker, get_current_user
from modules.iam.domain.models import User, UserRole
from pydantic import BaseModel, field_validator

router = APIRouter(prefix="/customers", tags=["Customers"])

class CustomerCreate(BaseModel):
    name: str
    tax_id: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None

    @field_validator("tax_id")
    @classmethod
    def _validate_tax_id(cls, v):
        try:
            return validate_tax_id(v)
        except TaxIdValidationError as e:
            raise ValueError(str(e))

class CustomerRead(CustomerCreate):
    id: int

# Removed duplicate imports

@router.post("/", response_model=CustomerRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def create_customer(data: CustomerCreate, db: AsyncSession = Depends(get_db)):
    customer = Customer(**data.model_dump())
    db.add(customer)
    try:
        await db.commit()
        await db.refresh(customer)
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=400, detail="Customer usually already exists")
    return customer

@router.get("/", response_model=list[CustomerRead], dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.EMPLOYEE]))])
async def list_customers(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Customer).offset(skip).limit(limit))
    return result.scalars().all()

@router.delete("/{customer_id}", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def delete_customer(customer_id: int, db: AsyncSession = Depends(get_db)):
    """Hard delete customer. Blocks if has any sale, ledger entry, or payment associated."""
    customer = await db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    sale_count = (await db.execute(
        select(func.count(Sale.id)).where(Sale.customer_id == customer_id)
    )).scalar() or 0
    ledger_count = (await db.execute(
        select(func.count(CustomerLedger.id)).where(CustomerLedger.customer_id == customer_id)
    )).scalar() or 0
    payment_count = (await db.execute(
        select(func.count(Payment.id)).where(Payment.customer_id == customer_id)
    )).scalar() or 0

    if sale_count + ledger_count + payment_count > 0:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Cannot delete: customer has historical references.",
                "references": {"sales": sale_count, "ledger_entries": ledger_count, "payments": payment_count},
            },
        )

    await db.delete(customer)
    await db.commit()
    return {"status": "deleted", "customer_id": customer_id}


@router.put("/{customer_id}", response_model=CustomerRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def update_customer(customer_id: int, data: CustomerCreate, db: AsyncSession = Depends(get_db)):
    customer = await db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    
    for key, value in data.model_dump().items():
        setattr(customer, key, value)
    
    await db.commit()
    await db.refresh(customer)
    return customer

from datetime import datetime, timedelta
from sqlalchemy import func

@router.get("/analytics/summary", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def get_customer_analytics(
    days: int | None = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Returns total customers and new customers in the last N days (with trend).
    """
    # 1. Total Customers
    total_stmt = select(func.count(Customer.id))
    total_customers = (await db.execute(total_stmt)).scalar() or 0

    # 2. New Customers (Current Period)
    lookback = days if days else 7
    cutoff_date = datetime.utcnow() - timedelta(days=lookback)
    
    new_stmt = select(func.count(Customer.id)).where(Customer.created_at >= cutoff_date)
    new_customers = (await db.execute(new_stmt)).scalar() or 0

    # 3. New Customers (Previous Period)
    prev_cutoff = cutoff_date - timedelta(days=lookback)
    prev_stmt = select(func.count(Customer.id)).where(
        Customer.created_at >= prev_cutoff,
        Customer.created_at < cutoff_date
    )
    prev_new_customers = (await db.execute(prev_stmt)).scalar() or 0

    # 4. Calculate Trend
    trend = 0.0
    if prev_new_customers == 0:
        trend = 100.0 if new_customers > 0 else 0.0
    else:
        trend = ((new_customers - prev_new_customers) / prev_new_customers) * 100.0

    return {
        "total_customers": total_customers,
        "new_customers": new_customers,
        "new_customers_trend": trend
    }
