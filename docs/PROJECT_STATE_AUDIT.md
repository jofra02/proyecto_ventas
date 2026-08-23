# Project State Audit — proyecto_ventas

**Date:** 2026-05-04
**Branch:** `analysis/project-state-audit`
**Blueprint reference:** `blueprints/architecture.md`
**Previous audit:** 2026-02-27 (superseded — see "Done since 2026-02-27" below)

---

## Executive Summary

| Layer | Completion | Production-Ready? |
|-------|-----------|-------------------|
| **Backend** | ~85% | Casi — falta document VOID + reverse, payment allocation completo, cancelación completa de picks |
| **Frontend** | ~90% | Sí para uso interno — falta dashboard custom view real, edición de cost categories |
| **Infrastructure** | ~95% | Sí — Docker stack OK, migraciones auto-run, admin auto-seeded, logging con trace_id |

Los flujos centrales (POS → Sale → Document → Payment) funcionan end-to-end. **FEFO/FIFO**, **stock release** y **cancelación de venta** ya están operativos. Quedan vacíos en el flujo de reverso de documentos (VOID con devolución de stock + asiento contrario en AR), allocation explícita de pagos, y consistencia en separación de capas (servicio vs router) en varios módulos. Ver "Drift map for Phase 2" al final.

---

## Done since 2026-02-27

Ítems del audit anterior que ahora están **resueltos**:

- **FEFO/FIFO** implementado en `backend/modules/inventory/application/service.py:49-123` (`_select_batches_fefo_fifo`). FEFO si el producto tiene `track_expiry`, FIFO en caso contrario.
- **`release_stock`** implementado en `backend/modules/inventory/application/service.py:189-237`. Crea movimientos `RELEASE` matchando reservas previas por `reference_id`.
- **Cancelación de venta libera stock** en `backend/modules/sales/api/v1/router.py:106+` (`cancel_sale`).
- **Negative stock warnings**: `reserve_stock` y `commit_stock` retornan warnings cuando el stock disponible queda < 0.
- **Audit trail**: `core/audit.py` con tabla `audit_logs` (migración `4a1af5f5ea87`) usado en confirm/cancel de sales y en invoicing.
- **Structured logging + trace_id**: `core/logging.py` con `TraceMiddleware` montado en `main.py`.
- **Unified error model**: `AppError` y `generic_error_handler` registrados en `main.py`. Respuestas con `code`, `message`, `details`, `trace_id`.
- **Admin module manifest**: `backend/modules/admin/manifest.py` ahora existe (consistente con el resto).
- **Printing module registrado**: tiene `manifest.py` y router montado vía registry.
- **`SalesPerformanceView` / `InventoryHealthView`** ya **NO son stubs** — tienen widgets reales (`SalesTrendWidget`+`TopProductsWidget` y `LowStockWidget`+`NegativeStockWidget` respectivamente).
- **Picking frontend** existe (`frontend/src/features/picking/PickingView.jsx`) y está cableado a `/picking` en `App.jsx` y al sidebar.
- **`is_active` en User**, **`phone`/`address` en Customer**, **`payment_allocations`** todo en migración `4a1af5f5ea87`.
- **Bridge ESC/POS** con estado de conexión expuesto en el header del POS.

---

## Done in this audit pass (2026-05-04 cleanup)

Cambios concretos hechos al revisar el estado:

- **Wiring de routers**: `backend/app/main.py` registraba 8 routers DOS veces (directo + vía `registry.include_routers`). Eliminado el doble registro.
- **`module_registry.py`**: removida función `register_modules()` muerta + sus imports top-level (incluido un `printing_router` importado *después* de su uso, que sólo no rompía porque nadie llamaba la función).
- **`accounts_receivable` router cableado**: el frontend (`CustomerAccount.jsx`) consumía `/accounts-receivable/{id}/balance` y `/ledger`, pero el manifest declaraba `router=None` → endpoint roto. Ahora `manifest.py` expone el router.
- **`generic_error_handler`** registrado en `main.py` (estaba definido pero nunca enganchado).
- **`backend/core/events.py`** eliminado (52 líneas de EventBus sin un solo `subscribe`/`publish` en todo el código).
- **Printing service**: eliminado el monkey-patch de `product_separator`; método ahora vive directamente en `EscPosBuilder`.
- **`SaleRead.items`** ahora usa `SaleItemRead` (antes apuntaba a `SaleItemCreate`, schema de escritura).
- **6 archivos huérfanos frontend borrados**: `CheckoutModal`, `CreateUserModal`, `CustomerModal`, `QuickCustomerModal`, `ReceiveStockModal`, `PaymentList-PC-WIN11` (este último era una copia de conflicto de OneDrive).
- **`console.log` de debug removidos** en `Shell.jsx`, `Dashboard.jsx`, `DashboardGrid.jsx`.
- **Currency**: `frontend/src/utils/format.js` ahora exporta `formatCurrency` con `Intl('es-AR', currency: 'ARS')`. Reemplazado el USD hardcoded en `dashboard/registry.jsx`, `RecentTransactionsWidget`, `SalesTrendWidget` (Y-axis y tooltip).

---

## Module-by-Module Status (2026-05-04)

### 1. IAM — 85%
- JWT, RoleChecker, role-based redirect ✓
- User CRUD completo (create/update/deactivate) ✓
- `is_active` en modelo + migración ✓
- `custom_permissions` aún no se enforce en backend (sólo en frontend) — ⚠️
- No password reset endpoint — ⚠️

### 2. Catalog — 80%
- Producto, barcodes, suppliers, cost components ✓
- CRUD + add barcode ✓
- Lógica en router (sin service layer) — drift, ver Fase 2
- Sin modelo de categorías (blueprint lo menciona) — ⚠️

### 3. Inventory — 85%
- Warehouse seed automático ✓
- Batches con expiry/manufacture ✓
- StockMovement ledger (IN/OUT/ADJUST/RESERVE/RELEASE/COMMIT) ✓
- **FEFO/FIFO en `_select_batches_fefo_fifo`** ✓
- `reserve_stock` / `commit_stock` / `release_stock` ✓
- Negative stock warnings ✓
- Hardcoded `warehouse_id=1` en frontend en algunos lugares — ⚠️
- Aún sin prevención dura de stock negativo (sólo warning) — ⚠️ por diseño?

### 4. Sales — 85%
- DRAFT → CONFIRMED → CANCELLED ✓
- Confirm reserva stock + audit log ✓
- Cancel libera stock + audit log ✓
- Analytics (summary, trend, top products) ✓
- Frontend POS, CheckoutDrawer (Sale → Doc → Pay) ✓
- Sales history con detalle + impresión ✓

### 5. Invoicing — 70%
- Document model con DRAFT/ISSUED/VOID ✓
- Issue → commit stock + post a AR + snapshot fiscal ✓
- **VOID endpoint aún sin reversa de stock + asiento AR contrario** — 🔴
- Endpoints sin `RoleChecker` — ⚠️

### 6. Finance / Payments — 65%
- Payment con `idempotency_key` (409 en duplicado) ✓
- CostCategory + ProductCostComponent ✓
- **Tabla `payment_allocations` creada en migración**, modelo existe — pendiente exponer endpoints de allocate/deallocate y rollup de saldos por documento — ⚠️
- Sin payment reversal/refund — ⚠️
- Frontend: cost category create OK, edit/delete pendiente — ⚠️

### 7. Accounts Receivable — 70%
- CustomerLedger (debit/credit/adjustment) ✓
- `posting_invoice` / `posting_payment` ✓
- **Router GET (balance + ledger) ahora montado** ✓ (en este pass)
- Sin endpoint de adjustment — ⚠️
- Sin reportes aging — ⚠️

### 8. Customers — 70%
- Customer con tax_id, phone, address ✓
- CRUD + analytics summary ✓
- Lista sin búsqueda/filtro — ⚠️

### 9. Suppliers — 75%
- CRUD list/create/update + M2M con productos ✓
- Sin DELETE — ⚠️

### 10. Picking — 60%
- PickTask + PickScanEvent ✓
- Crear task desde sale confirmado ✓
- Scan valida barcode → producto en sale ✓
- **PickingView frontend cableado** ✓
- **Sin endpoint de complete/finalize task** — 🔴
- Sin enforcement FEFO durante picking — ⚠️

### 11. Printing — 60%
- EscPosBuilder con QR, separator, alineación ✓
- `/printing/generate-raw` endpoint ✓
- Module registrado vía manifest ✓
- Bridge frontend con fallback browser print ✓
- Sin PDF — ⚠️

### 12. Admin — 75%
- SystemSetting key-value ✓
- Get/upsert single + batch ✓
- Module list endpoint ✓
- `manifest.py` ahora existe (consistente) ✓
- `/modules` endpoint sigue público (sin RoleChecker) — ⚠️

### 13. Dashboard — 85%
- Overview con stat cards, sales trend, top products, low stock, recent transactions ✓
- Drag-and-drop con localStorage ✓
- Sales Performance + Inventory Health views funcionales ✓
- **CustomView sigue siendo placeholder** ("Build Your Custom View" + botón "Add First Widget") — ⚠️
- Currency ahora en ARS centralizado ✓

---

## Blueprint Compliance Matrix (2026-05-04)

| Requirement | Status | Notes |
|-------------|--------|-------|
| Modular plugin architecture | ✅ | Module registry funciona, doble-mount eliminado |
| Domain-first logic | ⚠️ | Sólo `inventory`, `accounts_receivable`, `admin`, `iam` (security) tienen capa application; el resto pone lógica en router |
| Event-based integration | ❌ | Direct service calls. `core/events.py` removido en este pass; reactivar cuando exista el primer publisher real |
| FEFO rotation | ✅ | Implementado |
| FIFO rotation | ✅ | Implementado |
| Stock ledger (movements) | ✅ | StockMovement OK |
| Reserve / release / commit | ✅ | Tres métodos completos |
| Negative stock prevention | ⚠️ | Sólo warnings, no bloqueo |
| Document VOID + reversal | ❌ | Sin endpoint |
| Payment idempotency | ✅ | 409 en duplicado |
| Payment allocation a documentos | ⚠️ | Tabla y modelo creados; falta endpoint y rollup |
| Customer ledger (AR) | ✅ | OK + router ahora montado |
| Fiscal snapshot en docs | ✅ | OK |
| Ticket rendering | ⚠️ | ESC/POS OK, sin PDF |
| Picking + barcode | ⚠️ | Backend + frontend OK, falta complete |
| Audit trail | ⚠️ | Existe pero usado solo en sales/invoicing |
| Structured logging + trace_id | ✅ | TraceMiddleware + logging |
| Unified error model | ✅ | AppError + generic handler registrados |
| Cursor-based pagination | ❌ | Offset pagination |
| warehouse_id always present | ✅ | OK |

---

## Roadmap to Production (actualizado)

### P0 — Bloqueantes
1. **Document VOID** con reversa de stock (mov contrario) y asiento contrario en AR.
2. **Pick task complete** endpoint + UI.
3. **Negative stock prevention** (decisión: ¿bloquear o solo warning?). Si bloqueo, agregar config flag.

### P1 — Core completeness
4. **Payment allocation** endpoints + rollup de saldo por documento.
5. **Adjustment** en AR.
6. **Custom permissions** enforcement en backend.
7. **`/modules`** y otros endpoints sin `RoleChecker`: cerrar.

### P2 — Feature completeness
8. **CustomView** dashboard real (selección de widgets, persistencia).
9. **Cost category** edit/delete (back + front).
10. **Categories** modelo en Catalog.
11. **Customer search/filter**, **Supplier delete**.
12. **PDF rendering** alternativo a ESC/POS.

### P3 — Hardening (Etapa 4)
13. **Service layer extraction** en módulos que la mezclan con router (ver drift map).
14. **Authorization audit** por endpoint, granularidad de `RequireRole` en frontend.
15. **Audit trail** ampliado (todos los cambios de estado críticos).
16. **Cursor pagination** en endpoints de listado.
17. **Cobertura de tests E2E** (`backend/tests/test_e2e_flows.py` ya cubre 8 flujos — integrar a CI).
18. **Event-based integration** (reescribir el bus si decidimos ir a eventos).

---

## Drift Map for Phase 2

Hallazgos de consistencia que **no se arreglan** en esta limpieza pero se documentan para discutir después:

### Backend
1. **Capa de servicio inconsistente**:
   - **Con servicio**: `inventory` (canónico), `accounts_receivable` (`AccountService`), `admin` (`SystemSettingsService`), `iam` (`security.py`).
   - **Sin servicio**: `catalog`, `customers`, `invoicing` (orquesta stock+AR inline), `sales` (sólo `analytics_service`), `suppliers`, `finance`, `picking`.
2. **Gaps de autorización**:
   - `invoicing` (issue/void/list/get) sin `RoleChecker`.
   - `customers` list sólo con `get_current_user`, sin role check.
   - `admin/modules` totalmente público.
   - Algunos endpoints de `catalog` sin auth.
3. **Schemas**: convención `XCreate`/`XRead`/`XUpdate` en general consistente (ver bug ya fixeado de `SaleRead.items`).
4. **Async correctness**: ✅ uniforme.

### Frontend
5. **Abstracción de API**: solo `dashboard/services/dashboardService.js` envuelve el cliente; el resto llama `api.get/post` desde componentes.
6. **`RequireRole` muy grueso**: una sola declaración para todo `/*` con `['ADMIN','SUPERVISOR']`; sin granularidad por feature.
7. **Estados hardcoded** repartidos por componentes (`'CONFIRMED'`/`'CANCELLED'`/`'ISSUED'`); sin enum compartido.
8. **CUIT/DNI**: sin validación centralizada.
9. **`t()` translations**: gaps puntuales (placeholders en inglés, status labels hardcoded).

### Infra / Tests
10. **`backend/tests/test_e2e_flows.py`** existe pero no está integrado a CI; cubre 8 flujos E2E sólidos.

---

*Este audit reemplaza al del 2026-02-27. Archivado allí está el roadmap original; las gaps que figuran arriba son las que persisten o aparecieron al revisar el código actual.*
