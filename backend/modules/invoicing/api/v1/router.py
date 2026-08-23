from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from core.database import get_db
from modules.invoicing.application.issuance_service import IssuanceService
from modules.invoicing.domain.models import Document
from modules.sales.domain.models import Sale
from modules.iam.api.v1.router import RoleChecker, get_current_user
from modules.iam.domain.models import User, UserRole
from pydantic import BaseModel

router = APIRouter(prefix="/documents", tags=["Invoicing"])


class IssueDocumentRequest(BaseModel):
    sale_id: int


@router.post("/issue", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def issue_document(
    data: IssueDocumentRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = IssuanceService(db)
    result = await service.issue_document(sale_id=data.sale_id, actor_id=current_user.id)
    await db.commit()
    return result


@router.post("/{document_id}/void", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def void_document(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = IssuanceService(db)
    result = await service.void_document(document_id=document_id, actor_id=current_user.id)
    await db.commit()
    return result


@router.get("/", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def list_documents(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    stmt = select(Document).order_by(Document.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{document_id}", dependencies=[Depends(RoleChecker([UserRole.ADMIN, UserRole.SUPERVISOR]))])
async def get_document(document_id: int, db: AsyncSession = Depends(get_db)):
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Fetch linked sale for items snapshot
    sale = await db.get(Sale, doc.sale_id) if doc.sale_id else None
    return {
        "document": doc,
        "items": sale.items if sale else [],
        "customer_id": sale.customer_id if sale else None,
    }


@router.delete("/{document_id}", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def delete_document(
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Hard delete document. Blocks ISSUED (must VOID first) and any with payment allocations."""
    from sqlalchemy import func as sql_func
    from modules.invoicing.domain.models import DocumentStatus
    from modules.finance.domain.models import PaymentAllocation
    from core.audit import log_audit

    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if doc.status == DocumentStatus.ISSUED.value:
        raise HTTPException(status_code=403, detail="Cannot delete: document is ISSUED. Void it first.")

    alloc_count = (await db.execute(
        select(sql_func.count(PaymentAllocation.id)).where(PaymentAllocation.document_id == document_id)
    )).scalar() or 0

    if alloc_count > 0:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Cannot delete: document has payment allocations.",
                "references": {"allocations": alloc_count},
            },
        )

    await log_audit(db, "Document", document_id, "DELETE", actor_id=current_user.id,
                    old_values={"status": doc.status}, new_values=None)
    await db.delete(doc)
    await db.commit()
    return {"status": "deleted", "document_id": document_id}
