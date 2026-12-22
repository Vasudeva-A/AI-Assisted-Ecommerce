param(
    [switch]$SkipOllama
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "env.ps1")

function Write-PidFile {
    param([string]$Name, [int]$ProcessId)
    Set-Content -Path (Join-Path $script:LogsDir "$Name.pid") -Value $ProcessId -Encoding ASCII
}

function Test-TcpPort {
    param([string]$HostName = "127.0.0.1", [int]$Port)
    try {
        $addresses = [System.Net.Dns]::GetHostAddresses($HostName)
    } catch {
        return $false
    }
    foreach ($addr in $addresses) {
        $client = New-Object System.Net.Sockets.TcpClient($addr.AddressFamily)
        try {
            $async = $client.BeginConnect($addr, $Port, $null, $null)
            if ($async.AsyncWaitHandle.WaitOne(400, $false) -and $client.Connected) {
                $client.EndConnect($async)
                return $true
            }
        } catch {
        } finally {
            $client.Close()
        }
    }
    return $false
}

function Start-Ollama {
    $ollamaExe = Join-Path $script:OllamaDir "ollama.exe"
    if (-not (Test-Path $ollamaExe)) {
        Write-Host "Ollama: not installed yet. Run scripts\setup-tools.ps1 first."
        return
    }
    $uri = [Uri]$env:OLLAMA_HOST
    if (Test-TcpPort -HostName $uri.Host -Port $uri.Port) {
        Write-Host "Ollama: already listening on $($env:OLLAMA_HOST)."
        return
    }
    $outLog = Join-Path $script:LogsDir "ollama.log"
    $errLog = Join-Path $script:LogsDir "ollama-err.log"
    Write-Host "Ollama: starting on $($env:OLLAMA_HOST)..."
    $proc = Start-Process -FilePath $ollamaExe -ArgumentList "serve" -PassThru -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    Write-PidFile -Name "ollama" -ProcessId $proc.Id
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 300
        if (Test-TcpPort -HostName $uri.Host -Port $uri.Port) {
            Write-Host "Ollama: running (PID $($proc.Id))."
            return
        }
    }
    Write-Host "Ollama: started (PID $($proc.Id)), still initializing. Check logs\ollama-err.log."
}

function Start-Django {
    $managePy = Join-Path $script:BackendDir "manage.py"
    $venvPython = Join-Path $script:VenvDir "Scripts\python.exe"
    if (-not (Test-Path $managePy)) {
        Write-Host "Django: not created yet (added in Phase 1)."
        return
    }
    if (Test-TcpPort -Port 8000) {
        Write-Host "Django: already listening on 127.0.0.1:8000."
        return
    }
    $outLog = Join-Path $script:LogsDir "django.log"
    $errLog = Join-Path $script:LogsDir "django-err.log"
    Write-Host "Django: starting on http://127.0.0.1:8000..."
    $proc = Start-Process -FilePath $venvPython -ArgumentList "manage.py runserver 127.0.0.1:8000 --noreload" -WorkingDirectory $script:BackendDir -PassThru -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    Write-PidFile -Name "django" -ProcessId $proc.Id
    Write-Host "Django: running (PID $($proc.Id))."
}

function Start-Vite {
    $pkgJson = Join-Path $script:FrontendDir "package.json"
    $nodeExe = Join-Path $script:NodeDir "node.exe"
    $viteBin = Join-Path $script:FrontendDir "node_modules\vite\bin\vite.js"
    if (-not (Test-Path $pkgJson)) {
        Write-Host "Frontend (Vite): not created yet (added in Phase 1)."
        return
    }
    if (-not (Test-Path $viteBin)) {
        Write-Host "Frontend (Vite): node_modules missing. Run npm install in frontend\."
        return
    }
    if (Test-TcpPort -HostName "localhost" -Port 5173) {
        Write-Host "Frontend (Vite): already listening on http://localhost:5173."
        return
    }
    $outLog = Join-Path $script:LogsDir "vite.log"
    $errLog = Join-Path $script:LogsDir "vite-err.log"
    Write-Host "Frontend (Vite): starting on http://localhost:5173..."
    $proc = Start-Process -FilePath $nodeExe -ArgumentList "`"$viteBin`" --host localhost --port 5173 --strictPort" -WorkingDirectory $script:FrontendDir -PassThru -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    Write-PidFile -Name "vite" -ProcessId $proc.Id
    Write-Host "Frontend (Vite): running (PID $($proc.Id))."
}

if (-not $SkipOllama) {
    Start-Ollama
}
Start-Django
Start-Vite
