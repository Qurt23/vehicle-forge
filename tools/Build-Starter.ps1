# SPDX-License-Identifier: GPL-3.0-only
# Run in a Windows x64 VS developer shell. Output never replaces a reviewed binary.
param([Parameter(Mandatory=$true)][string]$Destination)
$ErrorActionPreference = 'Stop'
$output = [IO.Path]::GetFullPath($Destination)
if (Test-Path -LiteralPath $output) { throw 'Choose a new build directory.' }
[IO.Directory]::CreateDirectory($output) | Out-Null
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    & rc.exe /nologo /fo "$output\starter.res" tools\studio_entry.rc
    if ($LASTEXITCODE) { throw 'Icon compilation failed' }
    & cl.exe /nologo /W4 /WX /c /GS /O1 /Zl /Brepro "/Fo$output\starter.obj" tools\studio_entry.c
    if ($LASTEXITCODE) { throw 'Starter compilation failed' }
    & link.exe /nologo /NODEFAULTLIB /ENTRY:start /SUBSYSTEM:WINDOWS /MACHINE:X64 /DYNAMICBASE /NXCOMPAT /HIGHENTROPYVA /CETCOMPAT /Brepro /INCREMENTAL:NO "/OUT:$output\VehicleForge.exe" "$output\starter.obj" "$output\starter.res" kernel32.lib shell32.lib user32.lib
    if ($LASTEXITCODE) { throw 'Starter link failed' }
    Get-FileHash -Algorithm SHA256 -LiteralPath "$output\VehicleForge.exe"
} finally {
    Pop-Location
}
