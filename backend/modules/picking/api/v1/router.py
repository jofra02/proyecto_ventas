from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from core.database import get_db
from modules.iam.api.v1.router import RoleChecker
from modules.iam.domain.models import UserRole
from modules.picking.application.service import PickingService
from pydantic import BaseModel

router = APIRouter(prefix="/picking", tags=["Picking"])

_PICKING_ROLES = [UserRole.ADMIN, UserRole.SUPERVISOR, UserRole.EMPLOYEE]


class PickTaskRead(BaseModel):
    id: int
    sale_id: int
    status: str
    scan_count: int = 0


class ScanRequest(BaseModel):
    task_id: int
    barcode: str


class ScanResponse(BaseModel):
    status: str  # MATCH, MISMATCH, NOT_FOUND
    product_name: str | None = None
    scanned_qty: int
    required_qty: int


@router.post("/tasks", response_model=PickTaskRead, dependencies=[Depends(RoleChecker(_PICKING_ROLES))])
async def create_pick_task(sale_id: int, db: AsyncSession = Depends(get_db)):
    service = PickingService(db)
    result = await service.create_task(sale_id=sale_id)
    await db.commit()
    return result


@router.post("/scan", response_model=ScanResponse, dependencies=[Depends(RoleChecker(_PICKING_ROLES))])
async def register_scan(data: ScanRequest, db: AsyncSession = Depends(get_db)):
    service = PickingService(db)
    result = await service.register_scan(task_id=data.task_id, barcode=data.barcode)
    await db.commit()
    return result


@router.post("/tasks/{task_id}/complete", dependencies=[Depends(RoleChecker(_PICKING_ROLES))])
async def complete_pick_task(task_id: int, db: AsyncSession = Depends(get_db)):
    service = PickingService(db)
    result = await service.complete_task(task_id=task_id)
    await db.commit()
    return result


@router.get("/tasks", dependencies=[Depends(RoleChecker(_PICKING_ROLES))])
async def list_pick_tasks(status: str | None = None, db: AsyncSession = Depends(get_db)):
    service = PickingService(db)
    return await service.list_tasks(status=status)
