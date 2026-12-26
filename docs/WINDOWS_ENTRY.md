# Windows source entry point

Open VehicleForge.exe after extracting the entire repository ZIP to a local folder. Keep the starter beside Start Vehicle Forge.cmd. The command file is also a fallback. Only --verify-offline is accepted as an argument. An empty cache needs a normal online start before offline verification.

The tiny x64 application opens the existing command file in its own directory, waits for setup and returns the status. Windows runs the fixed command through its system cmd.exe with AutoRun and delayed expansion disabled. Paths and caller text are never formatted into the command. No elevation, registry edits, installer, embedded interpreter or runner code. Download policy remains in the command file and tools/bootstrap.py. Use a trusted complete archive. A self-check inside an untrusted ZIP cannot authenticate its origin.

## Maintainer verification

Use an x64 Visual Studio developer PowerShell in the repository root with MSVC 14.51.36231 and Windows SDK 10.0.26100.0. Run the following with a new output directory.

```powershell
./tools/Build-Starter.ps1 -Destination (Join-Path $env:TEMP 'vf-starter-build')
dumpbin /dependents (Join-Path $env:TEMP 'vf-starter-build/VehicleForge.exe')
```

Source inputs are [C](../tools/studio_entry.c), [resource](../tools/studio_entry.rc), [project icon](../assets/branding/app.ico) and [build recipe](../tools/Build-Starter.ps1). Vehicle Forge source is [GPL-3.0-only](../LICENSE). The executable is unsigned, 27,136 bytes. SHA-256 is `e27e25845309c1674931a5889692db3ab847cb427c46624728d47bf4c24a210c`. Two independent output directories produced this digest. Only KERNEL32, SHELL32 and USER32 are imported. No C runtime is linked. The [archive checker](../tools/check_bundle.py) binds the executable and all four inputs to separate digests. Any change requires independent review and a new build comparison. The [encoder](../compiler/prebuilt/NOTICES.md) has its own source, verification and distribution requirements.
