$ErrorActionPreference = "Continue"
. (Join-Path $PSScriptRoot "env.ps1")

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

function Show-ServiceStatus {
    param([string]$Name, [string]$HostName = "127.0.0.1", [int]$Port, [string]$Note = "")
    if (Test-TcpPort -HostName $HostName -Port $Port) {
        Write-Host ("{0,-12} UP    {1}:{2} {3}" -f $Name, $HostName, $Port, $Note)
    } else {
        Write-Host ("{0,-12} DOWN  {1}:{2} {3}" -f $Name, $HostName, $Port, $Note)
    }
}

$ollamaUri = [Uri]$env:OLLAMA_HOST
$sqliteFile = Join-Path $script:BackendDir "db.sqlite3"
$sqliteNote = if (Test-Path $sqliteFile) { "READY backend\db.sqlite3" } else { "PENDING (created in Phase 1)" }
$djangoReady = if (Test-Path (Join-Path $script:BackendDir "manage.py")) { "" } else { "(Phase 1)" }
$viteReady = if (Test-Path (Join-Path $script:FrontendDir "package.json")) { "" } else { "(Phase 1)" }
$ollamaReady = if (Test-Path (Join-Path $script:OllamaDir "ollama.exe")) { "" } else { "(not installed)" }

Write-Host ("{0,-12} {1}" -f "SQLite", $sqliteNote)
Show-ServiceStatus -Name "Ollama" -HostName $ollamaUri.Host -Port $ollamaUri.Port -Note $ollamaReady
Show-ServiceStatus -Name "Django" -Port 8000 -Note $djangoReady
Show-ServiceStatus -Name "Vite" -HostName "localhost" -Port 5173 -Note $viteReady
