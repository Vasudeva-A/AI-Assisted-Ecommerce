# Backup and Restore Guide (SQLite & Media)

Store backups **outside the git repository** (for example, `D:\kora-backups\`) so secrets and customer data are never committed.

## 1. Back Up SQLite Safely

Use Python's built-in SQLite backup API so the snapshot is consistent even while the app is running (avoid plain `Copy-Item` on a busy DB):

```powershell
. .\scripts\env.ps1
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backupDir = "D:\kora-backups\$stamp"
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null

.\backend\.venv\Scripts\python.exe -c "import sqlite3; src=sqlite3.connect(r'backend\db.sqlite3'); dst=sqlite3.connect(r'$backupDir\db.sqlite3'); src.backup(dst); dst.close(); src.close(); print('DB backup complete')"
```

## 2. Back Up Media Uploads

```powershell
if (Test-Path .\backend\media) {
    Compress-Archive -Path .\backend\media\* -DestinationPath "$backupDir\media.zip" -Force
}
```

Also keep a separate encrypted/private copy of `.env` (never push it to GitHub).

## 3. Restore SQLite & Media

1. Stop all running project services first:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\stop.ps1
```

2. Restore the database and media files from your chosen backup folder:

```powershell
$backupDir = "D:\kora-backups\YYYYMMDD-HHMMSS"
Copy-Item "$backupDir\db.sqlite3" .\backend\db.sqlite3 -Force
if (Test-Path "$backupDir\media.zip") {
    Remove-Item .\backend\media\* -Recurse -Force -ErrorAction SilentlyContinue
    Expand-Archive -Path "$backupDir\media.zip" -DestinationPath .\backend\media -Force
}
```

3. Verify integrity and pending migrations:

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate --plan
Pop-Location
```

4. Restart services with `.\scripts\start.ps1`.

## 4. Portable JSON Export (Optional, DB-Independent)

For moving data between SQLite and PostgreSQL, use Django's `dumpdata`:

```powershell
. .\scripts\env.ps1
Push-Location .\backend
.\.venv\Scripts\python.exe manage.py dumpdata --natural-foreign --natural-primary --exclude contenttypes --exclude auth.permission --indent 2 -o "$backupDir\data.json"
Pop-Location
```
