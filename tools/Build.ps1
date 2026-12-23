param([string]$Python = "python", [switch]$Offline)
$ErrorActionPreference = 'Stop'
$previous = $env:CARGO_NET_OFFLINE
Push-Location -LiteralPath (Split-Path $PSScriptRoot)
try {
    if ($Offline) { $env:CARGO_NET_OFFLINE = 'true' }
    & $Python -B -c "from tools.setup_sources import prepare_encoder; print(prepare_encoder(progress=print))"
    if ($LASTEXITCODE) { throw 'Vehicle compiler setup failed. See docs/BUILD.md.' }
} finally {
    $env:CARGO_NET_OFFLINE = $previous
    Pop-Location
}
