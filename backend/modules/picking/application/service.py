"""
PickingService — task lifecycle, scan validation, completion summary.

Caller (router) commits the txn.
"""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from modules.catalog.domain.models import Product, ProductBarcode
from modules.picking.domain.models import PickScanEvent, PickTask, PickTaskStatus
from modules.sales.domain.models import Sale, SaleStatus


_SCAN_RESULT_MATCH = "MATCH"
_SCAN_RESULT_MISMATCH = "MISMATCH"
_SCAN_RESULT_NOT_FOUND = "NOT_FOUND"


class PickingService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_task(self, sale_id: int) -> dict:
        sale = await self.db.get(Sale, sale_id)
        if not sale:
            raise HTTPException(status_code=404, detail="Sale not found")
        if sale.status != SaleStatus.CONFIRMED.value:
            raise HTTPException(status_code=400, detail="Sale must be CONFIRMED to start picking")

        existing = await self.db.execute(select(PickTask).where(PickTask.sale_id == sale_id))
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Picking task already exists for this sale")

        task = PickTask(sale_id=sale_id, status=PickTaskStatus.PENDING.value)
        self.db.add(task)
        await self.db.flush()
        return {"id": task.id, "sale_id": task.sale_id, "status": task.status, "scan_count": 0}

    async def register_scan(self, task_id: int, barcode: str) -> dict:
        task = await self.db.get(PickTask, task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Pick task not found")

        barcode_row = (await self.db.execute(
            select(ProductBarcode).where(ProductBarcode.barcode == barcode)
        )).scalar_one_or_none()

        if not barcode_row:
            return {"status": _SCAN_RESULT_NOT_FOUND, "scanned_qty": 0, "required_qty": 0}

        product = await self.db.get(Product, barcode_row.product_id)
        sale = await self.db.get(Sale, task.sale_id)
        target_item = next((i for i in sale.items if i.product_id == product.id), None)

        if not target_item:
            return {
                "status": _SCAN_RESULT_MISMATCH,
                "product_name": product.name,
                "scanned_qty": 0,
                "required_qty": 0,
            }

        event = PickScanEvent(
            task_id=task.id,
            barcode_scanned=barcode,
            product_id=product.id,
        )
        self.db.add(event)

        if task.status == PickTaskStatus.PENDING.value:
            task.status = PickTaskStatus.IN_PROGRESS.value

        await self.db.flush()

        scanned_qty = (await self.db.execute(
            select(func.count(PickScanEvent.id))
            .where(PickScanEvent.task_id == task.id)
            .where(PickScanEvent.product_id == product.id)
        )).scalar()

        return {
            "status": _SCAN_RESULT_MATCH,
            "product_name": product.name,
            "scanned_qty": scanned_qty,
            "required_qty": int(target_item.qty),
        }

    async def complete_task(self, task_id: int) -> dict:
        task = await self.db.get(PickTask, task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Pick task not found")
        if task.status != PickTaskStatus.IN_PROGRESS.value:
            raise HTTPException(status_code=400, detail="Task must be IN_PROGRESS to complete")

        sale = await self.db.get(Sale, task.sale_id)
        if not sale:
            raise HTTPException(status_code=404, detail="Linked sale not found")

        summary = []
        all_matched = True
        for item in sale.items:
            scanned = (await self.db.execute(
                select(func.count(PickScanEvent.id))
                .where(PickScanEvent.task_id == task.id)
                .where(PickScanEvent.product_id == item.product_id)
            )).scalar() or 0
            required = int(item.qty)
            matched = scanned >= required
            if not matched:
                all_matched = False
            summary.append({
                "product_id": item.product_id,
                "required": required,
                "scanned": scanned,
                "matched": matched,
            })

        task.status = PickTaskStatus.COMPLETED.value
        return {
            "task_id": task.id,
            "status": PickTaskStatus.COMPLETED.value,
            "all_matched": all_matched,
            "items": summary,
        }

    async def list_tasks(self, status: str | None = None) -> list[dict]:
        stmt = select(PickTask).order_by(PickTask.created_at.desc())
        if status:
            stmt = stmt.where(PickTask.status == status)
        result = await self.db.execute(stmt)
        tasks = result.scalars().all()
        return [
            {"id": t.id, "sale_id": t.sale_id, "status": t.status, "created_at": t.created_at}
            for t in tasks
        ]
