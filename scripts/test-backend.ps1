$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Python = Join-Path $Root ".python\Python311-embed\python.exe"

if (-not (Test-Path $Python)) {
    throw "Python embebido no encontrado en .python\Python311-embed\python.exe."
}

Push-Location $Backend
try {
    & $Python -m pytest tests
}
finally {
    Pop-Location
}
