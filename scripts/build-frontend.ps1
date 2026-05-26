param(
    [switch]$Install
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Frontend = Join-Path $Root "frontend"

$nodeCandidates = @(
    (Join-Path $Root ".local-bin\node.cmd")
)

$codexBin = Join-Path $env:LOCALAPPDATA "OpenAI\Codex\bin"
if (Test-Path $codexBin) {
    $nodeCandidates += Get-ChildItem -Path $codexBin -Filter node.exe -Recurse -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending |
        Select-Object -ExpandProperty FullName
}

$Node = $nodeCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Node) {
    throw "No usable Node.js runtime was found. Expected .local-bin\node.cmd or Codex bundled node.exe."
}

$npmCli = Join-Path $env:LOCALAPPDATA "Programs\kimi-desktop\resources\resources\runtime\node_modules\npm\bin\npm-cli.js"
if (-not (Test-Path $npmCli)) {
    throw "npm CLI was not found at $npmCli."
}

$nodeDir = Split-Path -Parent (Resolve-Path $Node)
$env:PATH = "$nodeDir;$env:PATH"

Push-Location $Frontend
try {
    if ($Install -or -not (Test-Path "node_modules")) {
        & $Node $npmCli install
    }
    & $Node $npmCli run build
}
finally {
    Pop-Location
}
