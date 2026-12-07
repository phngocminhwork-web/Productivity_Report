param(
    [string]$DataRoot = "M:\",
    [int]$Port = 8765,
    [string]$ApiKey = "",
    [switch]$WithTunnel
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = "python"
}

$env:EM_DATA_ROOT = $DataRoot
if ($ApiKey) {
    $env:FACTORY_API_KEY = $ApiKey
}

Write-Host "Starting Factory API server (EM_DATA_ROOT=$DataRoot, port=$Port)..."
if ($WithTunnel) {
    $Cloudflared = Get-Command cloudflared -ErrorAction SilentlyContinue
    if (-not $Cloudflared) {
        Write-Warning "cloudflared not found in PATH. Install from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
    } else {
        Start-Process -NoNewWindow -FilePath $Cloudflared.Source -ArgumentList "tunnel", "--url", "http://127.0.0.1:$Port"
    }
}

Push-Location $RepoRoot
try {
    & $Python -m uvicorn productivity_web.app:app --host 127.0.0.1 --port $Port
} finally {
    Pop-Location
}
