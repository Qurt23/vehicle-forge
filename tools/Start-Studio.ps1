param(
    [string]$Python,
    [string]$WheelDirectory,
    [switch]$VerifyOffline,
    [switch]$BuildEncoder
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$probe = @"
import sys,sysconfig,struct,json,os
print(json.dumps(dict(version='.'.join(map(str,sys.version_info[:3])),platform=sysconfig.get_platform(),bits=struct.calcsize('P')*8,kind=sys.implementation.name,stable=sys.version_info.releaselevel=='final',gil=not sysconfig.get_config_var('Py_GIL_DISABLED'),base=os.path.normcase(sys._base_executable),env=sys.prefix!=sys.base_prefix)))
"@
$seen = @{}
function Invoke-StudioProbe([string]$path) {
    $out = & $path -I -c $probe 2>&1
    if ($LASTEXITCODE) { throw "Probe failed: $out" }
    return $out
}

function Read-PythonCandidate([string]$path) {
    if (!$path) { return }
    try {
        $path = (Get-Item -LiteralPath $path -ErrorAction Stop).FullName
        if ($seen.ContainsKey($path)) { return $seen[$path] }
        $seen[$path] = $null
        if ($path -match '\\Microsoft\\WindowsApps\\python[\d.]*\.exe$') {
            Write-Host "Skipping Store alias $path. Select the real executable with -Python."
            return
        }
        $result = Invoke-StudioProbe $path
        $info = $result | ConvertFrom-Json
        $v = [version]$info.version
        Write-Host "$path : $($info.kind) $v $($info.platform) $($info.bits)-bit"
        if ($info.kind -ne 'cpython' -or $info.platform -ne 'win-amd64' -or $info.bits -ne 64 -or
            !$info.stable -or !$info.gil -or $v.Major -ne 3 -or $v.Minor -notin 12,13,14,15) {
            Write-Host "Rejected: requires stable standard CPython 3.12-3.15 x64 (no prerelease or free-threaded builds)."
            return
        }
        $seen[$path] = [pscustomobject]@{Path=$path;Version=$v;Base=$info.base;Env=$info.env;Lock="studio/windows-runtime-py3$($v.Minor).lock"}
        return $seen[$path]
    } catch { Write-Host "Cannot use $path : $_" }
}

function Find-StudioPython {
    foreach ($tool in 'py.exe','pymanager.exe') {
        $cmd = Get-Command $tool -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if (!$cmd) { continue }
        try {
            if ($tool -eq 'pymanager.exe') { $lines = & $cmd.Source list --format=exe 2>$null }
            else { $lines = & $cmd.Source -0p 2>$null }
            foreach ($line in $lines) {
                if ($line -match '([A-Za-z]:\\.+?python\.exe)\s*$') { $Matches[1] }
            }
        } catch { Write-Host "$tool discovery failed: $_" }
    }
    foreach ($hive in 'HKCU:\Software\Python','HKLM:\Software\Python','HKLM:\Software\WOW6432Node\Python') {
        foreach ($entry in Get-Item "$hive\*\*\InstallPath" -ErrorAction SilentlyContinue) {
            try {
                if ($entry.GetValue('ExecutablePath')) { $entry.GetValue('ExecutablePath') }
                elseif ($entry.GetValue('')) { Join-Path $entry.GetValue('') 'python.exe' }
            } catch { Write-Host "Cannot inspect registry entry: $_" }
        }
    }
    foreach ($pattern in "$env:LOCALAPPDATA\Programs\Python\Python*\python.exe","$env:LOCALAPPDATA\Python\*\python.exe",
            "$env:ProgramFiles\Python*\python.exe","$env:SystemDrive\Python*\python.exe") {
        Get-Item $pattern -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName }
    }
    Get-Command python.exe,python3.exe,python3.1?.exe -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source }
}

function Get-StudioLockHash($lock) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $data = [IO.File]::ReadAllBytes((Join-Path $root $lock))
        return [BitConverter]::ToString($sha.ComputeHash($data)).Replace('-','')
    } finally { $sha.Dispose() }
}

function Test-StudioEnvironment($candidate) {
    if (!$candidate.Env) { return $false }
    try {
        & $candidate.Path -I tools/check_studio_env.py $candidate.Lock | Out-Host
        if ($LASTEXITCODE) { return $false }
        & $candidate.Path -I -m pip --isolated check | Out-Host
        return ($LASTEXITCODE -eq 0)
    } catch { Write-Host "Environment check failed: $_"; return $false }
}

function Get-StudioOptions($paths) {
    $basesSeen = @{}
    $paths | Sort-Object -Unique | ForEach-Object { Read-PythonCandidate $_ } |
        Sort-Object @{Expression='Version';Descending=$true},Path |
        Where-Object {
            if (!$basesSeen.ContainsKey($_.Base)) {
                $basesSeen[$_.Base] = $true
                $true
            }
        }
}

function Select-StudioEnvironment {
    $help = 'Install stable CPython 3.12-3.15 x64 from https://www.python.org/downloads/windows/ or pass -Python with the full python.exe path.'
    $preferred = $null
    if ($Python) {
        $exe = if (Test-Path -LiteralPath $Python) { $Python } else { (Get-Command $Python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source }
        $preferred = Read-PythonCandidate $exe
        if (!$preferred) { throw "Invalid -Python selection '$Python'. $help" }
    }
    $store = Join-Path $root 'build\studio-envs'
    $pointer = Join-Path $store 'current'
    $paths = @()
    if (Test-Path -LiteralPath $pointer -PathType Leaf) {
        $id = (Get-Content -LiteralPath $pointer -First 1 -ErrorAction SilentlyContinue)
        if ($id -match '^[a-f0-9]{32}$') { $paths += "$store\$id\Scripts\python.exe" }
    }
    $paths += "$root\.venv\Scripts\python.exe"
    $paths += @(Get-Item "$store\*\verified.lock" -ErrorAction SilentlyContinue | Sort-Object FullName |
        Where-Object { $_.Directory.Name -match '^[a-f0-9]{32}$' } |
        ForEach-Object { Join-Path $_.DirectoryName 'Scripts\python.exe' })
    $bases = @()
    foreach ($path in $paths) {
        if (!(Test-Path -LiteralPath $path -ErrorAction SilentlyContinue)) { continue }
        $candidate = Read-PythonCandidate $path
        if (!$candidate -or ($preferred -and $preferred.Base -ne $candidate.Base)) { continue }
        $marker = Join-Path (Split-Path (Split-Path $path)) 'verified.lock'
        $matchesLock = $path -eq "$root\.venv\Scripts\python.exe" -or (
            (Test-Path -LiteralPath $marker) -and
            (Get-Content -LiteralPath $marker -First 1 -ErrorAction SilentlyContinue) -eq (Get-StudioLockHash $candidate.Lock))
        if ($matchesLock -and (Test-StudioEnvironment $candidate)) { Write-Host "Reusing healthy Studio environment"; return $path }
        Write-Host "Environment incomplete. Keeping it until a working replacement is available."
        $bases += $candidate.Base
    }
    if ($preferred) { $options = @($preferred) }
    else {
        $options = @(Get-StudioOptions ($bases + @(Find-StudioPython)))
    }
    if (!$options.Count) { throw $help }
    foreach ($item in $options) {
        $id = [guid]::NewGuid().ToString('N')
        $target = Join-Path $store $id
        try {
            Write-Host "Preparing Studio with $($item.Path) in $target"
            & $item.Path -I -m venv $target | Out-Host
            if ($LASTEXITCODE) { throw 'venv failed. Check free space and Python venv/ensurepip support.' }
            $new = Read-PythonCandidate "$target\Scripts\python.exe"
            if (!$new -or $new.Base -ne $item.Base -or !$new.Env) { throw 'Unexpected virtual environment interpreter.' }
            $pipArgs = @('--isolated','--disable-pip-version-check','install','--only-binary=:all:','--require-hashes','-r',$new.Lock)
            if ($WheelDirectory) { $pipArgs += @('--no-index','--find-links',$WheelDirectory) }
            else { $pipArgs += @('--index-url','https://pypi.org/simple') }
            & $new.Path -I -m pip @pipArgs | Out-Host
            if ($LASTEXITCODE -or !(Test-StudioEnvironment $new)) { throw "Dependency check failed for $($new.Lock). Check the wheel hashes, network and Microsoft x64 runtime." }
            [IO.File]::WriteAllText("$target\verified.lock",(Get-StudioLockHash $new.Lock))
            $pending = Join-Path $store "$id.tmp"
            [IO.File]::WriteAllText($pending,$id)
            if ([IO.File]::Exists($pointer)) { [IO.File]::Replace($pending,$pointer,"$target\prior") }
            else { [IO.File]::Move($pending,$pointer) }
            return $new.Path
        } catch { Write-Host "Failed to prepare $($item.Path): $_" }
    }
    throw "No environment could be prepared. Check pip output above and retry. Existing environments are untouched. $help"
}

if ($WheelDirectory) { $WheelDirectory = (Resolve-Path -LiteralPath $WheelDirectory).Path }
if ($Python -and (Test-Path -LiteralPath $Python)) { $Python = (Resolve-Path -LiteralPath $Python).Path }
Push-Location -LiteralPath $root
try {
    $envPython = Select-StudioEnvironment
    Write-Host "Selected Studio interpreter: $envPython"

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
