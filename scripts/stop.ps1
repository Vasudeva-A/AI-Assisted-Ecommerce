$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "env.ps1")

function Stop-ByPidFile {
    param([string]$Name)
    $pidFile = Join-Path $script:LogsDir "$Name.pid"
    if (-not (Test-Path $pidFile)) {
        Write-Host "${Name}: no PID file."
        return
    }
    $rawPid = (Get-Content $pidFile -Raw).Trim()
    if ($rawPid -match '^\d+$') {
        $proc = Get-Process -Id ([int]$rawPid) -ErrorAction SilentlyContinue
        if ($proc) {
            & taskkill.exe /PID $rawPid /T /F | Out-Null
            Write-Host "${Name}: stopped (PID $rawPid)."
        } else {
            Write-Host "${Name}: not running (stale PID $rawPid)."
        }
    }
    Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}

Stop-ByPidFile -Name "vite"
Stop-ByPidFile -Name "django"
Stop-ByPidFile -Name "ollama"
