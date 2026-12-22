# SQLite to PostgreSQL Migration Guide

> **Status: UNTESTED** — Portable PostgreSQL was not downloaded in this project without explicit approval. All models and migrations use standard portable Django ORM fields (no SQLite-specific SQL or fields), and checkout/stock/coupon/refund transitions use conditional `F()` updates inside `transaction.atomic()`, which work cleanly on PostgreSQL as well.

## Steps

### 1. Install PostgreSQL Driver (in `backend\.venv`)

Add `psycopg[binary]>=3.2,<4.0` to `backend/requirements.txt` and install it inside your local venv:

```powershell
. .\scripts\env.ps1
.\backend\.venv\Scripts\pip.exe install "psycopg[binary]>=3.2,<4.0"
```

### 2. Back Up & Export Existing SQLite Data

Follow [backup-restore.md](backup-restore.md) to back up `backend/db.sqlite3` first, then export data while `DATABASE_URL` still points to SQLite:

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py dumpdata --natural-foreign --natural-primary --exclude contenttypes --exclude auth.permission --indent 2 -o ..\sqlite-export.json
Pop-Location
```

*(Delete `sqlite-export.json` afterward — it contains user emails and order data and must not be committed.)*

### 3. Update `DATABASE_URL`

Provision a PostgreSQL database (for example, Neon or Supabase — see [deployment.md](deployment.md), or a local portable PostgreSQL instance) and update `.env`:

```env
DATABASE_URL=postgresql://ecommerce_user:your-password@127.0.0.1:5432/ecommerce_db
```

### 4. Run Migrations on PostgreSQL

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py migrate
Pop-Location
```

### 5. Load Exported Data

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py loaddata ..\sqlite-export.json
Pop-Location
```

### 6. Verify

1. Check row counts match SQLite for `User`, `Category`, `Product`, `ProductVariant`, `Order`, `OrderItem`, `Review`, and `AuditLog`.
2. Verify `/api/v1/health/` returns `{"status": "ok", "database": "connected"}`.
3. Run the full test suite against PostgreSQL:
   ```powershell
   .\backend\.venv\Scripts\python.exe manage.py test
   ```
4. Delete `sqlite-export.json` after verifying the migrated database.
5. (Optional) Take advantage of PostgreSQL `EXPLAIN ANALYZE` to confirm index usage under your real data volume.
