param(
    [string]$Python = "python",
    [string]$WheelDirectory,
    [switch]$VerifyOffline,
    [switch]$BuildEncoder
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$interpreter = (Get-Command $Python -CommandType Application | Select-Object -First 1).Source
& $interpreter -c "import sys, sysconfig; sys.exit(0 if sys.version_info[:2] == (3,12) and sysconfig.get_platform() == 'win-amd64' else 1)"
if ($LASTEXITCODE) { throw 'Vehicle Forge requires official CPython 3.12 for Windows x64.' }

if ($WheelDirectory) { $WheelDirectory = (Resolve-Path -LiteralPath $WheelDirectory).Path }
Push-Location $root
try {
    $envPython = Join-Path $root '.venv/Scripts/python.exe'
    if (!(Test-Path -LiteralPath $envPython)) {
        & $interpreter -m venv .venv
        if ($LASTEXITCODE) { throw 'Could not create the local Python environment.' }
    }
    & $envPython -c "import sys, sysconfig; sys.exit(0 if sys.version_info[:2] == (3,12) and sysconfig.get_platform() == 'win-amd64' else 1)"
    if ($LASTEXITCODE) { throw 'Recreate this checkout .venv with CPython 3.12 x64.' }
    $pipArgs = @('--isolated','--disable-pip-version-check','install','--only-binary=:all:','--require-hashes','-r','studio/windows-runtime-py312.lock')
    if ($WheelDirectory) { $pipArgs += @('--no-index','--find-links',$WheelDirectory) }
    else { $pipArgs += @('--index-url','https://pypi.org/simple') }
    & $envPython -m pip @pipArgs
    if ($LASTEXITCODE) { throw 'Dependency installation failed. Check Python, network access or the specified wheel folder.' }
    & $envPython -m pip --isolated check
    if ($LASTEXITCODE) { throw 'Local Python environment failed dependency validation.' }

    if ($BuildEncoder) {
        & $envPython tools/build_preflight.py encoder
        if ($LASTEXITCODE) { throw 'Native encoder prerequisites failed. Run without -BuildEncoder to use the offline editor.' }
        & cargo build --locked --release --manifest-path compiler/texture_dictionary/Cargo.toml --target-dir build/cargo --bin vehicle-texture-dictionary
        if ($LASTEXITCODE) { throw 'Could not compile the encoder. Check Rust, MSVC and docs/BUILD.md.' }
        Copy-Item -LiteralPath build/cargo/release/vehicle-texture-dictionary.exe -Destination tools
    }
    $studioArgs = @('-s','studio/main.py')
    if ($VerifyOffline) { $studioArgs += '--verify-offline' }
    & $envPython @studioArgs
    if ($LASTEXITCODE) { throw 'Vehicle Forge exited with an error.' }
} finally {
    Pop-Location
}
