$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Frontend = Join-Path $Root "frontend"
$LocalBin = Join-Path $Root ".local-bin"
$CodexNodeBin = Join-Path $env:LOCALAPPDATA "OpenAI\Codex\bin\5b9024f90663758b"
$Node = Join-Path $CodexNodeBin "node.exe"
$NpmCli = Join-Path $env:LOCALAPPDATA "Programs\kimi-desktop\resources\resources\runtime\node_modules\npm\bin\npm-cli.js"

if (-not (Test-Path $Node)) {
    throw "Node.js usable no encontrado en $Node."
}
if (-not (Test-Path $NpmCli)) {
    throw "npm CLI no encontrado en $NpmCli."
}

$env:PATH = "$LocalBin;$CodexNodeBin;$env:PATH"
if (-not $env:VITE_API_URL) { $env:VITE_API_URL = "http://127.0.0.1:8000" }

Push-Location $Frontend
try {
    if (-not (Test-Path "node_modules")) {
        & $Node $NpmCli install
    }
    & $Node $NpmCli run dev -- --host 127.0.0.1 --port 5173
}
finally {
    Pop-Location
}
