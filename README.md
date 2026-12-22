# AI-Powered E-Commerce

Full-stack e-commerce web application with a custom React admin dashboard and a local Ollama AI shopping agent. All runtimes, dependencies, models, and caches stay inside this project folder.

## Stack

- Frontend: React (Vite), Tailwind CSS, Framer Motion
- Backend: Django 5.2, Django REST Framework, SimpleJWT
- Database: SQLite (read from `DATABASE_URL`; switchable to PostgreSQL later)
- AI Agent: Ollama (portable local binary, port `11435`, default model `qwen2.5:1.5b`)

## Documentation

- [Architecture plan (folder structure, ER diagram, API & page lists)](docs/architecture.md)
- [Google OAuth setup guide and redirect URI](docs/oauth-setup.md)

## Quick Start

1. Download and install portable tools locally inside `tools/` (creates `.env` with a generated `SECRET_KEY` if missing):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup-tools.ps1
```

2. Run database migrations:

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py migrate
Pop-Location
```

3. Start all services (or pass `-SkipOllama` when Ollama is not needed yet):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1 -SkipOllama
```

4. Check running services:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\status.ps1
```

5. Stop all project services:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\stop.ps1
```

## Local URLs and Files

- Frontend: `http://localhost:5173` (proxies `/api` and `/media` to Django at `http://127.0.0.1:8000` for same-origin cookies and CSRF)
- Backend API: `http://localhost:5173/api/v1/` (direct dev server: `http://127.0.0.1:8000/api/v1/`)
- Health check: `http://localhost:5173/api/v1/health/`
- SQLite database: `backend/db.sqlite3` (via `DATABASE_URL=sqlite:///db.sqlite3`)
- Ollama: `127.0.0.1:11435` (models in `tools/ollama-models`)

## Development Checks

Backend (from `backend/` after dot-sourcing `scripts\env.ps1`):

```powershell
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
```

Frontend (from `frontend/` after dot-sourcing `scripts\env.ps1`):

```powershell
npm run lint
npm run format:check
npm run build
```

## Development Email

Development uses Django's console email backend (`EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend`). Verification and password reset links are written to `logs\django.log` when running via `scripts\start.ps1`, or directly to stdout when running `manage.py runserver`.

## Local-Only Isolation

`scripts/env.ps1` sets `PATH`, `PIP_CACHE_DIR`, `NPM_CONFIG_CACHE`, `RUFF_CACHE_DIR`, `OLLAMA_MODELS`, `OLLAMA_HOST`, `TEMP`, and `TMP` strictly for the current PowerShell process and its children. Nothing is installed globally and no Windows registry or system PATH entries are modified.

## Seed Sample Data

Populate sample catalog items (with locally generated placeholder images) and sample coupons (`WELCOME10`, `FLAT300`, `EXPIRED50`). Both commands are safe to run multiple times without creating duplicates:

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py seed_catalog
.\.venv\Scripts\python.exe manage.py seed_coupons
Pop-Location
```

## Scheduled Commands

Release expired unpaid Razorpay orders (restores reserved stock and coupon usage):

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py release_expired_orders
Pop-Location
```

## Razorpay Test Mode

Set `RAZORPAY_KEY_ID` (must start with `rzp_test_`), `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` in `.env` to enable online payment on `/checkout`. Live keys (`rzp_live_...`) are refused. When keys are empty, online payment is hidden and only Cash on Delivery is shown.

## Create First Admin Account

No password is hardcoded. Set `ADMIN_EMAIL` / `ADMIN_PASSWORD` or follow the interactive prompt:

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py create_admin
Pop-Location
```

## Phase Status

- Phase 0: Plan and local environment setup (complete)
- Phase 1: Authentication and design base (complete)
- Phase 2: Catalog (complete)
- Phase 3A: Cart, wishlist, coupons, and COD checkout (complete)
- Phase 3B: Razorpay test mode, returns, invoice PDF, verified-buyer reviews (complete)
- Phase 4A: Admin dashboard operations (complete)
- Phase 4B: Admin users, roles, coupons, reviews, banners, and settings (complete, awaiting approval)
- Phase 5: AI agent with Ollama (pending)
- Phase 4: Admin dashboard (pending)
- Phase 5: AI agent with Ollama (pending)
- Phase 6: Design polish and animation (pending)
- Phase 7: Optimization and security (pending)
- Phase 8: Testing and delivery (pending)
