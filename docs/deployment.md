# Free-Tier Deployment Guide

This guide covers deploying **Kora Market** using free options, along with their verified limits and data-loss caveats (checked December 2026). Limits change over time, so re-check each provider's pricing page before launching.

## Summary of Free Options & Limits

| Component | Provider | Current Free Limits | Persistence & Caveats |
| :--- | :--- | :--- | :--- |
| **Backend (Django)** | **Render Free Web Service** | `750` instance-hours/month, spins down after `15 min` idle (~`1 min` cold start) | **Ephemeral disk.** Local SQLite DB and uploaded `media/` files are **permanently wiped** on spin-down, restart, or redeploy. No persistent disk on free tier. |
| **Database (PostgreSQL)** | **Neon Free Tier** | `1 GB` Postgres storage per project (`20 GB` account total), `100 CU-hours`/month, autoscales up to `2 CU`, suspends after `5 min` idle, `5 GB` egress | **Persistent.** Recommended over SQLite for any cloud deployment. |
| **Database (Alt.)** | **Supabase Free Tier** | `500 MB` DB per active project (max `2` active), `1 GB` file storage (`50 MB` max upload), `5 GB` DB egress, shared CPU / `0.5 GB` RAM | **Persistent**, but pauses after **`7 days` of inactivity** (manual resume). No automated backups on Free tier. |
| **Frontend (React/Vite)** | **Vercel Hobby** | `100 GB` CDN transfer/month, `1M` CDN requests/month, `100` deploys/day | **Non-commercial only.** Commercial/revenue sites require Pro (`$20/mo`). Static build only; set `VITE_API_BASE_URL` to your backend URL. |

## Critical Data-Loss Warnings

1. **Do NOT use SQLite on ephemeral cloud hosts (e.g., Render Free):** every idle spin-down (15 min) or redeploy wipes `backend/db.sqlite3`. Move to **Neon** or **Supabase PostgreSQL** first (see [postgres-migration.md](postgres-migration.md)).
2. **Do NOT rely on local `backend/media/` on ephemeral hosts:** user avatars, product images, and banners stored on local disk are wiped on spin-down or redeploy. Use external object storage (e.g., Supabase Storage free 1 GB tier, Cloudflare R2, or Cloudinary) before deploying to production.
3. **Ollama AI Agent CANNOT run on free web tiers:** `qwen2.5:1.5b` requires **`~1.2 GB` RAM** plus CPU at load time and `~986 MB` disk. Render/free serverless instances do not have enough RAM or persistent model storage. On free cloud hosting:
   - Leave `OLLAMA_HOST` unreachable/empty and the chat widget will still handle **all deterministic/price-parsed intents** (`Show products under 2000`, `En cart la enna iruku?`, orders, wishlist, coupons, policies, SKU add-to-cart proposals) and gracefully show the friendly offline fallback for open-ended LLM prompts.
   - Or run Ollama on your own PC / a paid VPS with >= 4 GB RAM and expose it only through a private authenticated tunnel.

## Production Environment Checklist

Set these environment variables on your backend host (never commit `.env`):

- `DJANGO_SETTINGS_MODULE=config.settings.prod` (forces `DEBUG=False`, HTTPS cookies, HSTS, SSL redirect, CSP, and blocks console/file email backends)
- `SECRET_KEY` (long random string)
- `ALLOWED_HOSTS=your-api-domain.example.com`
- `DATABASE_URL=postgresql://...` (from Neon or Supabase)
- `FRONTEND_URL=https://your-frontend-domain.example.com`
- `CORS_ALLOWED_ORIGINS=https://your-frontend-domain.example.com`
- `CSRF_TRUSTED_ORIGINS=https://your-frontend-domain.example.com`
- `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` + SMTP credentials (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`)
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` (optional; see [oauth-setup.md](oauth-setup.md))
- `RAZORPAY_KEY_ID` (must start with `rzp_test_` in this build), `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` (optional)

> Note on multi-worker production: the default cache (`LocMemCache`) is per-process, so rate limits and the 60-second expired-order release lock are per worker. Switch `CACHES` to a shared cache (e.g., Redis) when running multiple workers.

## Running Production Build Checks Locally

```powershell
. .\scripts\env.ps1
$env:DJANGO_SETTINGS_MODULE = "config.settings.prod"
$env:SECRET_KEY = "temporary-check-secret-key-not-for-prod"
$env:ALLOWED_HOSTS = "example.com"
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py check --deploy
Pop-Location
```

Frontend build:

```powershell
. .\scripts\env.ps1
Push-Location .\frontend
npm run build
Pop-Location
```

Deploy `frontend/dist/` with an SPA fallback rewrite to `index.html`.
