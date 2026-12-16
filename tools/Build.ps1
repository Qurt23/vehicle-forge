param([string]$Python = "python", [switch]$Offline)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    $cargoArgs = @('build','--locked','--release','--manifest-path','compiler/texture_dictionary/Cargo.toml','--target-dir','build/cargo','--bin','vehicle-texture-dictionary')
    if ($Offline) { $cargoArgs += '--offline' }
    & cargo @cargoArgs
    if ($LASTEXITCODE) {throw 'Texture encoder build failed'}
    Copy-Item build/cargo/release/vehicle-texture-dictionary.exe tools
    & $Python -m PyInstaller --clean -y --windowed --onedir --name VehicleForge --icon assets/branding/app.ico --collect-all zopfli --collect-all imagecodecs --add-binary "tools/vehicle-texture-dictionary.exe;tools" --add-data "compiler/streams.json;." --add-data "assets/branding/app.ico;assets/branding" --add-data "examples/kestrel/kestrel.glb;examples/kestrel" --add-data "examples/kestrel/kestrel.vehicle;examples/kestrel" --paths compiler --paths research --paths studio --paths . --hidden-import OpenGL.platform.win32 --collect-submodules OpenGL.arrays --exclude-module tkinter --exclude-module scipy --exclude-module matplotlib studio/main.py
    if ($LASTEXITCODE) {throw 'Application build failed'}
} finally { Pop-Location }
