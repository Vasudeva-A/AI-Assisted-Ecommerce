param(
    [switch]$SkipOllama,
    [switch]$PullModel
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "env.ps1")

$DownloadsDir = Join-Path $script:CacheDir "downloads"

# Official PSF-signed NuGet zip avoids Windows Application Control blocks on unsigned DLLs.
$PythonUrl = "https://www.nuget.org/api/v2/package/python/3.12.10"
$NodeUrl = "https://nodejs.org/dist/v22.24.0/node-v22.24.0-win-x64.zip"
$OllamaUrl = "https://github.com/ollama/ollama/releases/download/v0.40.25/ollama-windows-amd64.zip"

function New-RandomSecret {
    param([int]$ByteLength = 48)
    $bytes = New-Object byte[] $ByteLength
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    return [System.Convert]::ToBase64String($bytes) -replace '[+/=]', ''
}

function Initialize-DotEnv {
    $envPath = Join-Path $script:ProjectRoot ".env"
    $examplePath = Join-Path $script:ProjectRoot ".env.example"
    if (Test-Path $envPath) {
        Write-Host ".env already exists, keeping current values."
        return
    }
    $content = Get-Content $examplePath -Raw
    $secretKey = New-RandomSecret -ByteLength 48
    $content = $content -replace 'SECRET_KEY=change-me-to-a-long-random-string', "SECRET_KEY=$secretKey"
    Set-Content -Path $envPath -Value $content -NoNewline -Encoding UTF8
    Import-DotEnv $envPath
    Write-Host "Created .env with generated SECRET_KEY."
}

function Get-Archive {
    param(
        [string]$Url,
        [string]$OutFile
    )
    if (Test-Path $OutFile) {
        Write-Host "Using cached archive: $(Split-Path -Leaf $OutFile)"
        return
    }
    Write-Host "Downloading $(Split-Path -Leaf $OutFile)..."
    $tempFile = "$OutFile.part"
    if (Test-Path $tempFile) {
        Remove-Item $tempFile -Force
    }
    & curl.exe -fSL --retry 3 --retry-delay 2 -o $tempFile $Url
    if ($LASTEXITCODE -ne 0) {
        throw "Download failed for $Url (exit code $LASTEXITCODE)"
    }
    Move-Item -Path $tempFile -Destination $OutFile -Force
}

function Install-PortablePython {
    $pythonExe = Join-Path $script:PythonDir "python.exe"
    if (Test-Path $pythonExe) {
        Write-Host "Portable Python already installed."
        return
    }
    $archive = Join-Path $DownloadsDir "python-3.12.10-win-x64.nupkg.zip"
    Get-Archive -Url $PythonUrl -OutFile $archive
    Write-Host "Extracting portable Python (official PSF signed build)..."
    $extractTemp = Join-Path $script:CacheDir "temp\py-extract"
    if (Test-Path $extractTemp) {
        Remove-Item $extractTemp -Recurse -Force
    }
    Ensure-Dir $extractTemp
    & tar.exe -xf $archive -C $extractTemp
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to extract Python package."
    }
    Ensure-Dir $script:PythonDir
    Move-Item -Path (Join-Path $extractTemp "tools\*") -Destination $script:PythonDir -Force
    Remove-Item $extractTemp -Recurse -Force
    if (-not (Test-Path $pythonExe)) {
        throw "python.exe not found after extraction."
    }
    Write-Host ("Installed " + (& $pythonExe --version))
}

function Initialize-Venv {
    $venvPython = Join-Path $script:VenvDir "Scripts\python.exe"
    if (Test-Path $venvPython) {
        Write-Host "Backend venv already exists."
        return
    }
    $basePython = Join-Path $script:PythonDir "python.exe"
    Ensure-Dir $script:BackendDir
    Write-Host "Creating Python virtual environment at backend\.venv..."
    & $basePython -m venv $script:VenvDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create virtual environment."
    }
    & $venvPython -m pip install --upgrade pip --no-warn-script-location
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to upgrade pip in venv."
    }
    Write-Host "Backend venv ready."
}

function Install-PortableNode {
    $nodeExe = Join-Path $script:NodeDir "node.exe"
    if (Test-Path $nodeExe) {
        Write-Host "Portable Node already installed."
        return
    }
    $archive = Join-Path $DownloadsDir "node-v22.24.0-win-x64.zip"
    Get-Archive -Url $NodeUrl -OutFile $archive
    Write-Host "Extracting portable Node..."
    Ensure-Dir $script:NodeDir
    & tar.exe -xf $archive -C $script:NodeDir --strip-components=1
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to extract Node archive."
    }
    Write-Host ("Installed Node " + (& $nodeExe --version))
}

function Install-PortableOllama {
    $ollamaExe = Join-Path $script:OllamaDir "ollama.exe"
    if (Test-Path $ollamaExe) {
        Write-Host "Portable Ollama already installed."
        return
    }
    $archive = Join-Path $DownloadsDir "ollama-windows-amd64.zip"
    Get-Archive -Url $OllamaUrl -OutFile $archive
    Write-Host "Extracting portable Ollama..."
    Ensure-Dir $script:OllamaDir
    & tar.exe -xf $archive -C $script:OllamaDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to extract Ollama archive."
    }
    if (-not (Test-Path $ollamaExe)) {
        throw "ollama.exe not found after extraction."
    }
    Write-Host ("Installed " + (& $ollamaExe --version))
}

function Invoke-PullOllamaModel {
    $model = if ($env:OLLAMA_MODEL) { $env:OLLAMA_MODEL } else { "qwen2.5:1.5b" }
    $ollamaExe = Join-Path $script:OllamaDir "ollama.exe"
    $stdoutLog = Join-Path $script:LogsDir "ollama-setup.log"
    $stderrLog = Join-Path $script:LogsDir "ollama-setup-err.log"
    Write-Host "Starting Ollama temporarily to pull model '$model'..."
    $proc = Start-Process -FilePath $ollamaExe -ArgumentList "serve" -PassThru -WindowStyle Hidden -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog
    try {
        $ready = $false
        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep -Milliseconds 500
            try {
                Invoke-RestMethod -Uri "$($env:OLLAMA_HOST)/api/tags" -TimeoutSec 2 | Out-Null
                $ready = $true
                break
            } catch {
            }
        }
        if (-not $ready) {
            throw "Ollama did not respond in time while pulling model."
        }
        & $ollamaExe pull $model
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to pull Ollama model '$model'."
        }
    } finally {
        if ($proc -and -not $proc.HasExited) {
            & taskkill.exe /PID $proc.Id /T /F | Out-Null
        }
    }
    Write-Host "Model '$model' is stored in tools\ollama-models."
}

Initialize-DotEnv
Install-PortablePython
Initialize-Venv
Install-PortableNode
if (-not $SkipOllama) {
    Install-PortableOllama
    if ($PullModel) {
        Invoke-PullOllamaModel
    }
}
Write-Host "Local tool setup complete."
