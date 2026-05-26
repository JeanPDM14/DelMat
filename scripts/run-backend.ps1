param(
    [switch]$Reload
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Python = Join-Path $Root ".python\Python311-embed\python.exe"
$Storage = Join-Path $Backend "storage"

if (-not (Test-Path $Python)) {
    throw "Python embebido no encontrado. Ejecute primero scripts\test-backend.ps1 para validar el entorno."
}

New-Item -ItemType Directory -Force $Storage | Out-Null

if (-not $env:DATABASE_URL) { $env:DATABASE_URL = "sqlite:///./delmat_runtime.db" }
if (-not $env:JWT_SECRET) { $env:JWT_SECRET = "delmat-local-dev-secret-change-me" }
if (-not $env:FILE_STORAGE_PATH) { $env:FILE_STORAGE_PATH = $Storage }
if (-not $env:ORTHANC_URL) { $env:ORTHANC_URL = "http://localhost:8042" }
if (-not $env:ORTHANC_USERNAME) { $env:ORTHANC_USERNAME = "orthanc" }
if (-not $env:ORTHANC_PASSWORD) { $env:ORTHANC_PASSWORD = "orthanc" }

Push-Location $Backend
try {
    if ($Reload) {
        & $Python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
    }
    else {
        & $Python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
    }
}
finally {
    Pop-Location
}
