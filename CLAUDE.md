# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

ERP/POS system for retail businesses (Argentine market). FastAPI async backend + React 19 frontend, Dockerized with PostgreSQL (prod) or SQLite (dev).

## Build & Run Commands

### Backend (`backend/`)
```bash
uv sync                                        # Install dependencies
uv run uvicorn app.main:app --reload --port 8000  # Dev server
uv run pytest                                   # Run tests
uv run pytest tests/test_file.py::test_name     # Single test
alembic upgrade head                            # Run DB migrations
alembic revision --autogenerate -m "description" # Create migration
```

### Frontend (`frontend/`)
```bash
npm ci                  # Install dependencies
npm run dev             # Vite dev server (port 5173)
npm run build           # Production build
npm run lint            # ESLint
```

### Docker (full stack)
```bash
docker compose up --build   # Start all services (db, backend, frontend)
```

## Architecture

### Backend — Modular FastAPI (async)

Entry point: `backend/app/main.py`. Uses a **Module Registry** pattern — each business domain is a self-contained module under `backend/modules/` with a strict structure:

```
modules/<name>/
├── domain/models.py        # SQLAlchemy ORM models
├── application/security.py # Business logic, auth helpers
├── api/v1/router.py        # FastAPI routes + Pydantic schemas
└── manifest.py             # Module self-registration
```

Modules are auto-discovered and registered via `app/module_registry.py`. All routes are prefixed `/api/v1/`.

**Key modules**: `iam` (auth/roles), `catalog` (products), `inventory` (warehouses/stock movements), `sales` (POS/orders), `customers` (CRM), `admin` (system settings), `invoicing`, `accounts_receivable`, `picking`, `finance`, `suppliers`, `printing`.

**Database**: SQLAlchemy 2.0 async (`AsyncSession`). Config in `core/database.py`, settings in `core/config.py`. Alembic migrations in `alembic/versions/`. On Docker startup, `entrypoint.sh` runs migrations and seeds the admin user (`admin`/`admin123`) and default warehouse automatically.

**Auth**: JWT (HS256) via `python-jose`. OAuth2 password flow at `/api/v1/auth/login`. Role-based access: `ADMIN`, `SUPERVISOR`, `EMPLOYEE`. Backend dependency `RoleChecker` enforces permissions per endpoint.

### Frontend — React 19 + Vite + Tailwind

Entry: `frontend/src/main.jsx` → `App.jsx` (routes). Feature-sliced organization under `src/features/` mirroring backend modules.

**Global state via Context providers** (wrapped in main.jsx):
- `AuthContext` (`src/hooks/useAuth.jsx`) — JWT in localStorage, auto-fetch `/auth/me`, 401 auto-logout
- `NotificationContext` — toast system with dedup
- `PrintContext` — printer bridge for receipts/invoices
- `LanguageContext` — i18n with `t(key)` translation

**API client**: Axios instance in `src/services/api.js` — auto-injects Bearer token, auto-logout on 401. Base URL from `VITE_API_BASE_URL`.

**Routing**: `/login` (public), `/pos` (employee), all other routes require ADMIN/SUPERVISOR via `RequireRole` component.

### Infrastructure

`docker-compose.yml` runs three services:
- **db**: PostgreSQL 15 with persisted volume
- **backend**: Multi-stage Dockerfile (uv builder → python:3.11-slim), non-root user, entrypoint runs migrations
- **frontend**: Multi-stage (node:20 build → nginx:alpine), nginx proxies `/api` to backend and handles SPA routing

### Environment Variables

Backend: `SECRET_KEY`, `DATABASE_URL` (or `DB_TYPE`/`DB_HOST`/`DB_PORT`/`DB_USER`/`DB_PASSWORD`/`DB_NAME`), `BACKEND_CORS_ORIGINS`, `ACCESS_TOKEN_EXPIRE_MINUTES`

Frontend: `VITE_API_BASE_URL`, `VITE_APP_NAME`

## Conventions

- Backend uses `uv` as package manager (not pip). Dependencies in `pyproject.toml`, lockfile is `uv.lock`.
- All backend DB operations are async — use `await` with `AsyncSession`, never blocking calls.
- Frontend uses npm. No state management library — React Context only.
- Tailwind for styling (custom theme in `tailwind.config.js`: primary `#2563eb`, sidebar `#1e293b`).
- Argentine locale: tax IDs are CUIT/DNI, currency is ARS, IVA tax handling in invoicing.
