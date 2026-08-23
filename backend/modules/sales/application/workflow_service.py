"""
SalesWorkflowService — state transitions for Sale aggregate.

Owns the DRAFT → CONFIRMED and {DRAFT,CONFIRMED} → CANCELLED transitions, including
side-effects: stock reservation/release and audit trail. Caller (router) commits the txn.
"""
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from core.audit import log_audit
from modules.inventory.application.service import StockService
from modules.sales.domain.models import Sale, SaleStatus


class SalesWorkflowService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.stock = StockService(db)

    async def confirm_sale(self, sale_id: int, actor_id: int | None = None) -> dict:
        sale = await self.db.get(Sale, sale_id)
        if not sale:
            raise HTTPException(status_code=404, detail="Sale not found")
        if sale.status != SaleStatus.DRAFT.value:
            raise HTTPException(status_code=400, detail="Sale can only be confirmed from DRAFT")

        warnings: list[str] = []
        for item in sale.items:
            if item.product and item.product.is_inventory_tracked:
                result = await self.stock.reserve_stock(
                    product_id=item.product_id,
                    warehouse_id=sale.warehouse_id,
                    qty=item.qty,
                    reference_id=f"SALE-{sale.id}",
                )
                warnings.extend(result.get("warnings", []))

        sale.status = SaleStatus.CONFIRMED.value
        await log_audit(
            self.db, "Sale", sale.id, "CONFIRM", actor_id=actor_id,
            old_values={"status": "DRAFT"}, new_values={"status": "CONFIRMED"},
        )
        return {"status": SaleStatus.CONFIRMED.value, "sale_id": sale.id, "warnings": warnings}

    async def cancel_sale(self, sale_id: int, actor_id: int | None = None) -> dict:
        sale = await self.db.get(Sale, sale_id)
        if not sale:
            raise HTTPException(status_code=404, detail="Sale not found")
        if sale.status not in (SaleStatus.DRAFT.value, SaleStatus.CONFIRMED.value):
            raise HTTPException(status_code=400, detail="Sale can only be cancelled from DRAFT or CONFIRMED")

        warnings: list[str] = []
        old_status = sale.status

        if sale.status == SaleStatus.CONFIRMED.value:
            for item in sale.items:
                if item.product and item.product.is_inventory_tracked:
                    result = await self.stock.release_stock(
                        product_id=item.product_id,
                        warehouse_id=sale.warehouse_id,
                        qty=item.qty,
                        reference_id=f"SALE-{sale.id}",
                    )
                    warnings.extend(result.get("warnings", []))

        sale.status = SaleStatus.CANCELLED.value
        await log_audit(
            self.db, "Sale", sale.id, "CANCEL", actor_id=actor_id,
            old_values={"status": old_status}, new_values={"status": "CANCELLED"},
        )
        return {"status": SaleStatus.CANCELLED.value, "sale_id": sale.id, "warnings": warnings}
