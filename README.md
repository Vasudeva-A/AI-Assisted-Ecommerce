# AI-Powered E-Commerce

Full-stack e-commerce web application with a custom React admin dashboard and a local Ollama AI shopping agent. All runtimes, dependencies, models, and caches stay inside this project folder.

## Stack

- Frontend: React (Vite), Tailwind CSS, Framer Motion
- Backend: Django, Django REST Framework
- Database: SQLite (read from `DATABASE_URL`; switchable to PostgreSQL later)
- AI Agent: Ollama (portable local binary, port `11435`, default model `qwen2.5:1.5b`)

## Documentation

- [Architecture plan (folder structure, ER diagram, API & page lists)](docs/architecture.md)

## Quick Start

1. Copy `.env.example` to `.env` and fill in local values (`scripts\setup-tools.ps1` creates `.env` with a random `SECRET_KEY` if missing).
2. Download and install portable tools locally inside `tools/`:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup-tools.ps1
```

3. Start all available project services:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

4. Check running services:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\status.ps1
```

5. Stop all project services:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\stop.ps1
```

## Local Ports and Files

- SQLite database (Phase 1+): `backend/db.sqlite3` (via `DATABASE_URL=sqlite:///db.sqlite3`)
- Ollama: `127.0.0.1:11435` (models in `tools/ollama-models`)
- Django API (Phase 1+): `127.0.0.1:8000`
- Vite Frontend (Phase 1+): `127.0.0.1:5173`

## Local-Only Isolation

`scripts/env.ps1` sets `PATH`, `PIP_CACHE_DIR`, `NPM_CONFIG_CACHE`, `RUFF_CACHE_DIR`, `OLLAMA_MODELS`, `OLLAMA_HOST`, `TEMP`, and `TMP` strictly for the current PowerShell process and its children. Nothing is installed globally and no Windows registry or system PATH entries are modified.

## Phase Status

- Phase 0: Plan and local environment setup (complete, awaiting approval)
- Phase 1: Authentication and design base (pending)
- Phase 2: Catalog (pending)
- Phase 3: Shopping (pending)
- Phase 4: Admin dashboard (pending)
- Phase 5: AI agent with Ollama (pending)
- Phase 6: Design polish and animation (pending)
- Phase 7: Optimization and security (pending)
- Phase 8: Testing and delivery (pending)
