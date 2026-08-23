"""
IssuanceService — orchestrates document issuance and void.

Responsibilities:
- Issue: snapshot fiscal settings, commit stock, post AR debit, audit.
- Void: release stock, post AR credit (reverse), audit.

Caller (router) is responsible for transaction commit. This service flushes intermediate writes.
"""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.audit import log_audit
from modules.accounts_receivable.application.service import AccountService
from modules.admin.domain.models import SystemSetting
from modules.inventory.application.service import StockService
from modules.invoicing.domain.models import Document, DocumentStatus
from modules.sales.domain.models import Sale


_FISCAL_SETTING_KEYS = ("store_name", "store_address", "store_cuit", "store_iva_status")


class IssuanceService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.stock = StockService(db)
        self.accounts = AccountService(db)

    async def _fetch_fiscal_snapshot(self) -> dict[str, str]:
        stmt = select(SystemSetting).where(SystemSetting.key.in_(_FISCAL_SETTING_KEYS))
        res = await self.db.execute(stmt)
        return {s.key: s.value for s in res.scalars().all()}

    async def issue_document(self, sale_id: int, actor_id: int | None = None) -> dict:
        sale = await self.db.get(Sale, sale_id)
        if not sale:
            raise HTTPException(status_code=404, detail="Sale not found")

        total = sum(item.qty * item.price for item in sale.items)
        snapshot = await self._fetch_fiscal_snapshot()

        doc = Document(
            sale_id=sale.id,
            status=DocumentStatus.ISSUED.value,
            total=total,
            store_name=snapshot.get("store_name", ""),
            store_address=snapshot.get("store_address", ""),
            store_cuit=snapshot.get("store_cuit", ""),
            store_iva_status=snapshot.get("store_iva_status", ""),
        )
        self.db.add(doc)
        await self.db.flush()

        warnings: list[str] = []
        for item in sale.items:
            if item.product and item.product.is_inventory_tracked:
                result = await self.stock.commit_stock(
                    product_id=item.product_id,
                    warehouse_id=sale.warehouse_id,
                    qty=item.qty,
                    reference_id=f"DOC-{doc.id}",
                )
                warnings.extend(result.get("warnings", []))

        if sale.customer_id:
            await self.accounts.posting_invoice(
                customer_id=sale.customer_id,
                amount=total,
                document_id=doc.id,
            )

        await log_audit(
            self.db, "Document", doc.id, "ISSUE",
            actor_id=actor_id,
            new_values={"sale_id": sale.id, "total": total},
        )

        return {
            "status": DocumentStatus.ISSUED.value,
            "document_id": doc.id,
            "total": total,
            "warnings": warnings,
        }

    async def void_document(self, document_id: int, actor_id: int | None = None) -> dict:
        doc = await self.db.get(Document, document_id)
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        if doc.status != DocumentStatus.ISSUED.value:
            raise HTTPException(status_code=400, detail="Only ISSUED documents can be voided")

        doc.status = DocumentStatus.VOID.value

        warnings: list[str] = []
        sale = await self.db.get(Sale, doc.sale_id) if doc.sale_id else None
        if sale:
            for item in sale.items:
                if item.product and item.product.is_inventory_tracked:
                    result = await self.stock.release_stock(
                        product_id=item.product_id,
                        warehouse_id=sale.warehouse_id,
                        qty=item.qty,
                        reference_id=f"DOC-{doc.id}",
                    )
                    warnings.extend(result.get("warnings", []))

            if sale.customer_id:
                await self.accounts.posting_invoice(
                    customer_id=sale.customer_id,
                    amount=-doc.total,
                    document_id=doc.id,
                )

        await log_audit(
            self.db, "Document", doc.id, "VOID",
            actor_id=actor_id,
            old_values={"status": "ISSUED"},
            new_values={"status": "VOID"},
        )

        return {
            "status": DocumentStatus.VOID.value,
            "document_id": doc.id,
            "warnings": warnings,
        }
