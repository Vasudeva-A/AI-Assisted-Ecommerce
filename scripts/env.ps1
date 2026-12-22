$script:ProjectRoot = Split-Path -Parent $PSScriptRoot
$script:ToolsDir = Join-Path $ProjectRoot "tools"
$script:CacheDir = Join-Path $ToolsDir "cache"
$script:LogsDir = Join-Path $ProjectRoot "logs"
$script:BackendDir = Join-Path $ProjectRoot "backend"
$script:FrontendDir = Join-Path $ProjectRoot "frontend"
$script:VenvDir = Join-Path $BackendDir ".venv"
$script:PythonDir = Join-Path $ToolsDir "python"
$script:NodeDir = Join-Path $ToolsDir "node"
$script:OllamaDir = Join-Path $ToolsDir "ollama"
$script:OllamaModelsDir = Join-Path $ToolsDir "ollama-models"

function Import-DotEnv {
    param([string]$Path = (Join-Path $script:ProjectRoot ".env"))
    if (-not (Test-Path $Path)) {
        return
    }
    foreach ($line in Get-Content $Path) {
        $trimmed = $line.Trim()
        if ($trimmed -eq "" -or $trimmed.StartsWith("#")) {
            continue
        }
        $eqIndex = $trimmed.IndexOf("=")
        if ($eqIndex -lt 1) {
            continue
        }
        $key = $trimmed.Substring(0, $eqIndex).Trim()
        $value = $trimmed.Substring($eqIndex + 1).Trim()
        if (($value.StartsWith('"') -and $value.EndsWith('"')) -or
            ($value.StartsWith("'") -and $value.EndsWith("'"))) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        Set-Item -Path "Env:$key" -Value $value
    }
}

function Ensure-Dir {
    param([string]$Path)
    if (-not (Test-Path $Path)) {
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }
}

Ensure-Dir $script:ToolsDir
Ensure-Dir $script:CacheDir
Ensure-Dir (Join-Path $script:CacheDir "pip")
Ensure-Dir (Join-Path $script:CacheDir "npm")
Ensure-Dir (Join-Path $script:CacheDir "ruff")
Ensure-Dir (Join-Path $script:CacheDir "temp")
Ensure-Dir (Join-Path $script:CacheDir "downloads")
Ensure-Dir $script:OllamaModelsDir
Ensure-Dir $script:LogsDir

Import-DotEnv

# Process-scoped paths and caches so nothing leaks to system dirs or registry.
$env:PIP_CACHE_DIR = Join-Path $script:CacheDir "pip"
$env:NPM_CONFIG_CACHE = Join-Path $script:CacheDir "npm"
$env:npm_config_cache = Join-Path $script:CacheDir "npm"
$env:RUFF_CACHE_DIR = Join-Path $script:CacheDir "ruff"
$env:TEMP = Join-Path $script:CacheDir "temp"
$env:TMP = Join-Path $script:CacheDir "temp"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONUSERBASE = Join-Path $script:CacheDir "python-user"
$env:OLLAMA_MODELS = $script:OllamaModelsDir

if (-not $env:OLLAMA_HOST) {
    $env:OLLAMA_HOST = "http://127.0.0.1:11435"
}
if (-not $env:OLLAMA_KEEP_ALIVE) {
    $env:OLLAMA_KEEP_ALIVE = "5m"
}

$localBins = @(
    (Join-Path $script:VenvDir "Scripts"),
    $script:PythonDir,
    $script:NodeDir,
    $script:OllamaDir
)
$existing = $localBins | Where-Object { Test-Path $_ }
if ($existing) {
    $env:PATH = ($existing -join ";") + ";" + $env:PATH
}
