from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, case
from fastapi import HTTPException
from datetime import datetime
from typing import Iterable

from modules.inventory.domain.models import StockMovement, StockMovementType, Batch
from modules.catalog.domain.models import Product
from modules.suppliers.domain.models import Supplier


class StockService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_available_stock(self, product_id: int, warehouse_id: int) -> float:
        """Returns current available quantity (IN + ADJUST - OUT - COMMIT)."""
        stmt = select(
            func.coalesce(func.sum(
                case(
                    (StockMovement.type == "IN", StockMovement.qty),
                    (StockMovement.type == "ADJUST", StockMovement.qty),
                    (StockMovement.type == "OUT", -StockMovement.qty),
                    (StockMovement.type == "COMMIT", -StockMovement.qty),
                    else_=0
                )
            ), 0)
        ).where(
            StockMovement.product_id == product_id,
            StockMovement.warehouse_id == warehouse_id
        )
        result = await self.db.execute(stmt)
        return result.scalar() or 0.0

    async def _get_batch_available_qty(self, batch_id: int) -> float:
        """Calculate available qty for a specific batch."""
        stmt = select(
            func.coalesce(func.sum(
                case(
                    (StockMovement.type == "IN", StockMovement.qty),
                    (StockMovement.type == "ADJUST", StockMovement.qty),
                    (StockMovement.type == "OUT", -StockMovement.qty),
                    (StockMovement.type == "COMMIT", -StockMovement.qty),
                    (StockMovement.type == "RESERVE", -StockMovement.qty),
                    (StockMovement.type == "RELEASE", StockMovement.qty),
                    else_=0
                )
            ), 0)
        ).where(StockMovement.batch_id == batch_id)
        result = await self.db.execute(stmt)
        return result.scalar() or 0.0

    async def _select_batches_fefo_fifo(self, product_id: int, warehouse_id: int, qty: float):
        """
        Select batches using FEFO (First Expired First Out) or FIFO (First In First Out).
        - If product tracks expiry → FEFO: order by expiry_date ASC NULLS LAST, then received_at ASC
        - Otherwise → FIFO: order by received_at ASC
        Returns list of (batch_id, allocated_qty). If no batches exist, returns [(None, qty)].
        """
        product = await self.db.get(Product, product_id)

        # Find batches for this product that have stock in this warehouse
        batch_stmt = (
            select(Batch.id, Batch.expiry_date, Batch.received_at)
            .where(Batch.product_id == product_id)
        )

        if product and product.track_expiry:
            # FEFO: expiry_date ASC NULLS LAST, then received_at ASC
            batch_stmt = batch_stmt.order_by(
                Batch.expiry_date.asc().nulls_last(),
                Batch.received_at.asc()
            )
        else:
            # FIFO: received_at ASC
            batch_stmt = batch_stmt.order_by(Batch.received_at.asc())

        result = await self.db.execute(batch_stmt)
        batches = result.all()

        if not batches:
            # No batches exist — create a single allocation without batch
            return [(None, qty)]

        allocations = []
        remaining = qty

        for batch in batches:
            if remaining <= 0:
                break

            # Calculate available qty for this batch in this warehouse
            avail_stmt = select(
                func.coalesce(func.sum(
                    case(
                        (StockMovement.type == "IN", StockMovement.qty),
                        (StockMovement.type == "ADJUST", StockMovement.qty),
                        (StockMovement.type == "OUT", -StockMovement.qty),
                        (StockMovement.type == "COMMIT", -StockMovement.qty),
                        (StockMovement.type == "RESERVE", -StockMovement.qty),
                        (StockMovement.type == "RELEASE", StockMovement.qty),
                        else_=0
                    )
                ), 0)
            ).where(
                StockMovement.batch_id == batch.id,
                StockMovement.warehouse_id == warehouse_id
            )
            avail_result = await self.db.execute(avail_stmt)
            available = avail_result.scalar() or 0.0

            if available <= 0:
                continue

            take = min(available, remaining)
            allocations.append((batch.id, take))
            remaining -= take

        if remaining > 0:
            # Not enough stock in batches — allocate remainder without batch (allows negative)
            if allocations:
                # Add remaining to last batch or as unbatched
                allocations.append((None, remaining))
            else:
                allocations.append((None, qty))

        return allocations

    async def reserve_stock(self, product_id: int, warehouse_id: int, qty: float, reference_id: str):
        """
        Creates RESERVE movements using FEFO/FIFO batch selection.
        Returns dict with movements list and optional warnings.
        """
        allocations = await self._select_batches_fefo_fifo(product_id, warehouse_id, qty)

        movements = []
        for batch_id, alloc_qty in allocations:
            movement = StockMovement(
                product_id=product_id,
                warehouse_id=warehouse_id,
                batch_id=batch_id,
                qty=alloc_qty,
                type=StockMovementType.RESERVE.value,
                reference_id=str(reference_id)
            )
            self.db.add(movement)
            movements.append(movement)

        await self.db.flush()

        # Check for negative stock warning
        warnings = []
        available = await self.get_available_stock(product_id, warehouse_id)
        if available < 0:
            product = await self.db.get(Product, product_id)
            name = product.name if product else f"ID:{product_id}"
            warnings.append(f"Stock for '{name}' is now negative ({available:.1f})")

        return {"movements": movements, "warnings": warnings}

    async def commit_stock(self, product_id: int, warehouse_id: int, qty: float, reference_id: str):
        """
        Creates COMMIT movements using FEFO/FIFO batch selection.
        Returns dict with movements list and optional warnings.
        """
        allocations = await self._select_batches_fefo_fifo(product_id, warehouse_id, qty)

        movements = []
        for batch_id, alloc_qty in allocations:
            movement = StockMovement(
                product_id=product_id,
                warehouse_id=warehouse_id,
                batch_id=batch_id,
                qty=alloc_qty,
                type=StockMovementType.COMMIT.value,
                reference_id=str(reference_id)
            )
            self.db.add(movement)
            movements.append(movement)

        await self.db.flush()

        # Check for negative stock warning
        warnings = []
        available = await self.get_available_stock(product_id, warehouse_id)
        if available < 0:
            product = await self.db.get(Product, product_id)
            name = product.name if product else f"ID:{product_id}"
            warnings.append(f"Stock for '{name}' is now negative ({available:.1f})")

        return {"movements": movements, "warnings": warnings}

    async def release_stock(self, product_id: int, warehouse_id: int, qty: float, reference_id: str):
        """
        Creates RELEASE movements to reverse RESERVE movements for a given reference.
        """
        # Find existing RESERVE movements for this reference
        stmt = select(StockMovement).where(
            StockMovement.product_id == product_id,
            StockMovement.warehouse_id == warehouse_id,
            StockMovement.reference_id == str(reference_id),
            StockMovement.type == StockMovementType.RESERVE.value
        )
        result = await self.db.execute(stmt)
        reserves = result.scalars().all()

        movements = []
        remaining = qty

        for reserve in reserves:
            if remaining <= 0:
                break
            release_qty = min(reserve.qty, remaining)
            movement = StockMovement(
                product_id=product_id,
                warehouse_id=warehouse_id,
                batch_id=reserve.batch_id,
                qty=release_qty,
                type=StockMovementType.RELEASE.value,
                reference_id=str(reference_id)
            )
            self.db.add(movement)
            movements.append(movement)
            remaining -= release_qty

        # If remaining > 0 (no matching reserves), still create a release
        if remaining > 0 and not movements:
            movement = StockMovement(
                product_id=product_id,
                warehouse_id=warehouse_id,
                qty=remaining,
                type=StockMovementType.RELEASE.value,
                reference_id=str(reference_id)
            )
            self.db.add(movement)
            movements.append(movement)

        await self.db.flush()

        warnings = []
        return {"movements": movements, "warnings": warnings}

    # ─── Receiving (single + batch) ────────────────────────────────────────

    async def receive_item(
        self,
        product_id: int,
        warehouse_id: int,
        qty: float,
        expiry_date: datetime | None = None,
        supplier_id: int | None = None,
    ) -> StockMovement:
        """Records a single IN movement, creating a Batch if needed (expiry or batch-tracked product).
        Snapshots supplier name into the movement so historical reads survive supplier deletion.
        """
        product = await self.db.get(Product, product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")

        batch_id: int | None = None
        if product.is_batch_tracked or expiry_date:
            batch = Batch(product_id=product_id, sku=product.sku, expiry_date=expiry_date)
            self.db.add(batch)
            await self.db.flush()
            batch_id = batch.id

        supplier_name: str | None = None
        if supplier_id is not None:
            supplier = await self.db.get(Supplier, supplier_id)
            if supplier:
                supplier_name = supplier.name

        movement = StockMovement(
            product_id=product_id,
            warehouse_id=warehouse_id,
            batch_id=batch_id,
            supplier_id=supplier_id,
            supplier_name=supplier_name,
            qty=qty,
            type=StockMovementType.IN.value,
        )
        self.db.add(movement)
        await self.db.flush()
        return movement

    async def receive_batch(
        self,
        warehouse_id: int,
        items: Iterable,
        default_supplier_id: int | None = None,
    ) -> list[StockMovement]:
        """
        Records multiple IN movements in one go.
        `items` is an iterable of objects with attrs: product_id, qty, supplier_id?, expiry_date?.
        """
        movements: list[StockMovement] = []
        for item in items:
            supplier_id = getattr(item, "supplier_id", None) or default_supplier_id
            try:
                movement = await self.receive_item(
                    product_id=item.product_id,
                    warehouse_id=warehouse_id,
                    qty=item.qty,
                    expiry_date=getattr(item, "expiry_date", None),
                    supplier_id=supplier_id,
                )
                movements.append(movement)
            except HTTPException:
                # Skip non-existent products silently (matches prior behavior)
                continue
        return movements

    # ─── Stock breakdown by supplier/batch ─────────────────────────────────

    async def get_stock_breakdown_by_supplier(self, product_id: int) -> list[dict]:
        """
        Aggregates available stock for a product grouped by supplier (and per batch within each supplier).
        Falls back to the snapshot `supplier_name` when supplier_id is NULL (i.e. supplier was deleted).
        """
        stmt = select(
            StockMovement.batch_id,
            StockMovement.supplier_id,
            StockMovement.supplier_name,
            func.sum(
                case(
                    (StockMovement.type == "IN", StockMovement.qty),
                    (StockMovement.type == "ADJUST", StockMovement.qty),
                    (StockMovement.type == "OUT", -StockMovement.qty),
                    (StockMovement.type == "COMMIT", -StockMovement.qty),
                    else_=0,
                )
            ).label("qty"),
        ).where(StockMovement.product_id == product_id).group_by(
            StockMovement.batch_id, StockMovement.supplier_id, StockMovement.supplier_name
        )
        result = await self.db.execute(stmt)

        details: list[dict] = []
        for row in result.all():
            qty = row.qty
            if qty <= 0:
                continue

            display_name = "Unknown / Mixed"
            batch_sku = "General"
            expiry = None

            if row.supplier_id:
                supplier = await self.db.get(Supplier, row.supplier_id)
                if supplier:
                    display_name = supplier.name
                elif row.supplier_name:
                    display_name = f"{row.supplier_name} (deleted)"
            elif row.supplier_name:
                display_name = f"{row.supplier_name} (deleted)"

            if row.batch_id:
                batch = await self.db.get(Batch, row.batch_id)
                if batch:
                    batch_sku = batch.sku
                    expiry = batch.expiry_date

            existing = next((d for d in details if d["supplier"] == display_name), None)
            if existing:
                existing["qty"] += qty
                existing["batches"].append({"sku": batch_sku, "qty": qty, "expiry": expiry})
            else:
                details.append({
                    "supplier": display_name,
                    "qty": qty,
                    "batches": [{"sku": batch_sku, "qty": qty, "expiry": expiry}],
                })
        return details
