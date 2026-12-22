# Kora Market — AI-Assisted E-Commerce

Full-stack e-commerce web application with a custom React admin dashboard and a local Ollama AI shopping agent. All runtimes, dependencies, models, and caches stay inside this project folder with no global installs, registry edits, or system PATH changes.

## Features

- **Authentication & Accounts:** custom `User` model, registration, email verification (console backend in dev), login/logout, forgot/reset/change password, profile & avatar upload, multiple addresses, account deactivation, httpOnly JWT cookies with refresh rotation & blacklisting, CSRF protection, login rate limiting, and optional Google OAuth.
- **Catalog:** categories (nested), brands, products, variants (SKU, color, size, price, MRP, stock), images, search (including SKU), filters (category, brand, price range, in-stock), allowlisted sorting, server-side pagination, and URL-synced filter state.
- **Shopping & Checkout:** guest cart merged on login, wishlist, coupons (expiry, min order, usage limits), COD checkout, Razorpay test-mode checkout (hidden when keys empty, live keys refused) with HMAC callback + webhook verification, idempotency keys, atomic conditional `F()` stock updates, single cancellation/refund restoration, return requests, invoice PDF (`fpdf2`), and verified-buyer reviews.
- **Admin Dashboard:** custom role-based React dashboard (`admin` vs `staff`), sales overview & daily chart, low stock alerts, product/variant/image/category/brand/stock CRUD, enforced order & return transitions, users/roles (self & last-admin guards), coupons, review moderation, scheduled banners, dynamic site settings, audit log, and formula-safe CSV export.
- **AI Shopping Agent (Ollama):** portable local `qwen2.5:1.5b` (`127.0.0.1:11435`), streaming SSE chat widget with product/order/coupon cards, English + Tanglish price parsing, deterministic tool routing for clear intents, fixed factual reply templates (no LLM-invented numbers), strict `request.user` scoping, guest catalog/policy-only access, unconfirmed `add_to_cart` / `cancel_order` proposals requiring a Confirm click, saved history, clear history, and offline fallback.
- **Design & Security:** consistent light/dark design tokens (WCAG-checked accent contrast), Framer Motion with `reducedMotion="user"`, lazy-loaded routes & images, modal focus trapping, responsive layouts (`360px`, `768px`, `1440px`), security headers middleware, safe JSON errors in production, and endpoint rate limits.

## Project Structure

```text
backend/
  config/            settings (base, dev, prod), urls, middleware, exceptions
  apps/
    accounts/        custom user, addresses, email tokens, JWT/CSRF, OAuth
    catalog/         categories, brands, products, variants, images, seed
    cart/            cart (guest merge), wishlist
    orders/          coupons, orders, Razorpay test mode, returns, invoice PDF, E2E test
    reviews/         verified-buyer reviews and moderation
    dashboard/       overview, admin/staff RBAC, audit logs, banners, site settings
    agent/           Ollama client, 12 fixed tools, Python router/templates, SSE chat
frontend/src/
  api/  components/  features/  hooks/  layouts/  pages/  routes/  utils/
scripts/             env.ps1, setup-tools.ps1, start.ps1, status.ps1, stop.ps1
docs/                architecture, oauth-setup, deployment, backup-restore, postgres-migration
tools/               local portable runtimes, caches, ollama-models (gitignored)
```

## Documentation

- [Architecture plan (folder structure, ER diagram, API & page lists)](docs/architecture.md)
- [Google OAuth setup guide and redirect URI](docs/oauth-setup.md)
- [Free-tier deployment guide and limits](docs/deployment.md)
- [Backup and restore guide (SQLite & media)](docs/backup-restore.md)
- [SQLite to PostgreSQL migration guide (untested)](docs/postgres-migration.md)

## Fresh-Clone Setup (Windows PowerShell)

1. Install portable Python `3.12.10`, Node.js `v22.24.0`, and Ollama `0.40.25` locally inside `tools/` (also generates `.env` with a random `SECRET_KEY` if missing). Pass `-PullModel` to download `qwen2.5:1.5b` (~986 MB) into `tools/ollama-models`, or `-SkipOllama` to skip Ollama:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup-tools.ps1
```

2. Install backend Python dependencies into `backend\.venv\` and apply database migrations:

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
Pop-Location
```

3. Install frontend packages inside `frontend\`:

```powershell
. .\scripts\env.ps1
Push-Location .\frontend
npm ci
Pop-Location
```

4. (Optional) Seed sample catalog items, local placeholder images, and sample coupons (`WELCOME10`, `FLAT300`, `EXPIRED50`). Safe to run multiple times without creating duplicates; creates no default passwords:

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py seed_catalog
.\.venv\Scripts\python.exe manage.py seed_coupons
Pop-Location
```

5. (Optional) Create your first admin account (no hardcoded password — prompts interactively or reads `ADMIN_EMAIL` / `ADMIN_PASSWORD`):

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py create_admin
Pop-Location
```

6. Start all services (add `-SkipOllama` if Ollama or the model is not needed):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

7. Check status or stop all services:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\status.ps1
powershell -ExecutionPolicy Bypass -File .\scripts\stop.ps1
```

## Local URLs

- Frontend: `http://localhost:5173` (proxies `/api` and `/media` to Django at `http://127.0.0.1:8000` for same-origin cookies and CSRF)
- Backend API: `http://localhost:5173/api/v1/`
- Health check: `http://localhost:5173/api/v1/health/`
- SQLite database: `backend/db.sqlite3` (via `DATABASE_URL=sqlite:///db.sqlite3`)
- Portable Ollama: `127.0.0.1:11435` (models in `tools/ollama-models`)

## Key `.env` Variables

| Key | Purpose | Default / Example |
| :--- | :--- | :--- |
| `DJANGO_SETTINGS_MODULE` | Django settings module | `config.settings.dev` (`config.settings.prod` in prod) |
| `SECRET_KEY` | Cryptographic secret (required) | Generated by `setup-tools.ps1` |
| `DEBUG` | Debug mode (`False` in prod) | `True` in dev |
| `ALLOWED_HOSTS` | Allowed HTTP hosts | `localhost,127.0.0.1` |
| `FRONTEND_URL` | Frontend origin for email/OAuth links | `http://localhost:5173` |
| `CORS_ALLOWED_ORIGINS` | Allowed CORS origins | `http://localhost:5173` |
| `CSRF_TRUSTED_ORIGINS` | Trusted CSRF origins | `http://localhost:5173` |
| `DATABASE_URL` | Database connection URL | `sqlite:///db.sqlite3` |
| `EMAIL_BACKEND` | Email backend (`smtp` forced in prod) | `django.core.mail.backends.console.EmailBackend` |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Optional Google OAuth (empty hides button) | empty |
| `GOOGLE_REDIRECT_URI` | Google OAuth callback URI | `http://localhost:5173/api/v1/auth/google/callback/` |
| `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` / `RAZORPAY_WEBHOOK_SECRET` | Optional Razorpay test keys (`rzp_test_...` only; live keys refused) | empty |
| `OLLAMA_HOST` | Portable Ollama URL | `http://127.0.0.1:11435` |
| `OLLAMA_MODEL` | Ollama model tag | `qwen2.5:1.5b` |
| `OLLAMA_TIMEOUT_SECONDS` | Per-turn wall-clock timeout | `60` |
| `OLLAMA_NUM_CTX` | Model context window | `4096` |
| `OLLAMA_NUM_PREDICT` | Max generated tokens per reply | `320` |
| `VITE_API_BASE_URL` | Leave empty in dev to use Vite proxy | empty |

## Useful Commands

```powershell
# Backend checks & tests (after dot-sourcing scripts\env.ps1)
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe manage.py release_expired_orders
Pop-Location

# Frontend checks & build (after dot-sourcing scripts\env.ps1)
Push-Location .\frontend
npm run lint
npm run format:check
npm run build
Pop-Location
```

## Known Limits & Mocked Integrations

- **Email:** uses Django's console email backend in development (links printed to `logs\django.log` or stdout). Configure SMTP for production.
- **Google OAuth:** fully implemented but tested without live Google credentials; button is hidden when `GOOGLE_CLIENT_ID`/`SECRET` are empty.
- **Razorpay:** test-mode integration verified with mocked HTTP and real HMAC-SHA256 signatures; live keys (`rzp_live_...`) are refused.
- **AI Agent (`qwen2.5:1.5b`):** runs on CPU (`~1.2 GB` RAM). Clear intents and price filters use deterministic Python routing + fixed templates; open-ended Tanglish phrasing outside those rules may be imperfect. Cannot run on free cloud web tiers.
- **Pillow advisory (`CVE-2026-137940`):** Medium-severity DoS in `ImageMath` on mode `I` TIFF images; latest available on PyPI is `13.0.0` (fixed in `13.1.0`). Our app never uses `ImageMath` and only allows `JPEG`, `PNG`, and `WEBP` uploads.
- **PostgreSQL migration:** documented in [docs/postgres-migration.md](docs/postgres-migration.md) but **not tested** against a live PostgreSQL server yet.
- **Single-process cache:** default `LocMemCache` scopes rate limits and the 60s expired-order lock per worker.

## Phase Status

- Phase 0: Plan and local environment setup (complete)
- Phase 1: Authentication and design base (complete)
- Phase 2: Catalog (complete)
- Phase 3A: Cart, wishlist, coupons, and COD checkout (complete)
- Phase 3B: Razorpay test mode, returns, invoice PDF, verified-buyer reviews (complete)
- Phase 4A: Admin dashboard operations (complete)
- Phase 4B: Admin users, roles, coupons, reviews, banners, and settings (complete)
- Phase 5: AI agent with Ollama + accuracy fixes (complete)
- Phase 6: Design polish and animation (complete)
- Phase 7: Optimization and security (complete)
- Phase 8: Testing and delivery (complete, awaiting approval)
