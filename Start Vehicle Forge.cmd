@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "VF_CHECK="
if /I "%~1"=="--verify-offline" set "VF_CHECK=--verify-offline"
set "VF_CACHE=%LOCALAPPDATA%\VehicleForge\Studio"
set "VF_PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
set "VF_EMBED=python-3.12.10-embed-amd64.zip"
set "VF_SHA=4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
:retry
echo Setting up Vehicle Forge. Studio will open automatically.
set "VF_PY="
if exist ".venv\Scripts\python.exe" call :probe "%CD%\.venv\Scripts\python.exe"
for /d %%D in ("build\studio-envs\*") do if exist "%%D\verified.lock" call :probe "%%~fD\Scripts\python.exe"
if defined VF_PY goto run
if exist "%VF_CACHE%\%VF_EMBED%" if exist "%VF_CACHE%\python-%VF_SHA%\python.exe" goto private
for %%V in (312 313 314 315) do if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" call :probe "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
for %%V in (312 313 314 315) do if exist "%ProgramFiles%\Python%%V\python.exe" call :probe "%ProgramFiles%\Python%%V\python.exe"
if defined VF_PY goto run
:private
echo Checking the private Python runtime. A missing copy needs 10.6 MiB from python.org.
"%VF_PS%" -NoProfile -NonInteractive -Command "$env:PSModulePath=$PSHOME+'\Modules'; $ErrorActionPreference='Stop'; Add-Type -AssemblyName System.IO.Compression.FileSystem; $c=$env:VF_CACHE; [IO.Directory]::CreateDirectory($c)|Out-Null; $zip=Join-Path $c $env:VF_EMBED; $dst=Join-Path $c ('python-'+$env:VF_SHA); $t=Join-Path $c ([guid]::NewGuid().ToString()); if(!(Test-Path -LiteralPath $zip) -or (Get-FileHash -LiteralPath $zip).Hash -ne $env:VF_SHA){$local=Join-Path (Join-Path (Get-Location).Path 'Offline') $env:VF_EMBED; $ProgressPreference='SilentlyContinue'; try{if((Test-Path -LiteralPath $local -PathType Leaf) -and (Get-FileHash -LiteralPath $local).Hash -eq $env:VF_SHA){Copy-Item -LiteralPath $local -Destination $t} elseif($env:VF_CHECK){throw 'Private Python missing from verified offline cache'} else {Invoke-WebRequest -UseBasicParsing -TimeoutSec 90 -Uri ('https://www.python.org/ftp/python/3.12.10/'+$env:VF_EMBED) -OutFile $t}; if((Get-FileHash -LiteralPath $t).Hash -ne $env:VF_SHA){throw 'Python verification failed'}; Move-Item -LiteralPath $t -Destination $zip -Force} finally{if(Test-Path -LiteralPath $t){Remove-Item -LiteralPath $t}}}; $archive=[IO.Compression.ZipFile]::OpenRead($zip); $valid=$true; try{foreach($item in $archive.Entries){$path=Join-Path $dst $item.FullName; if(!(Test-Path -LiteralPath $path -PathType Leaf)){$valid=$false;break}; $stream=$item.Open();try{if((Get-FileHash -LiteralPath $path).Hash -ne (Get-FileHash -InputStream $stream).Hash){$valid=$false;break}}finally{$stream.Dispose()}}; if($valid -and @(Get-ChildItem -LiteralPath $dst -Force).Count -ne $archive.Entries.Count){$valid=$false}}finally{$archive.Dispose()}; if(!$valid){[IO.Compression.ZipFile]::ExtractToDirectory($zip,$t); if(Test-Path -LiteralPath $dst){[IO.Directory]::Move($dst,($t+'.previous'))}; try{[IO.Directory]::Move($t,$dst)}catch{if(!(Test-Path -LiteralPath $dst) -and (Test-Path -LiteralPath ($t+'.previous'))){[IO.Directory]::Move(($t+'.previous'),$dst)}; throw}}"
if errorlevel 1 goto failed
set "VF_PY=%VF_CACHE%\python-%VF_SHA%\python.exe"
:run
"%VF_PY%" -I -B -X utf8 "tools\bootstrap.py" %VF_CHECK%
if not errorlevel 1 goto done
:failed
if defined VF_CHECK exit /b 1
echo Setup stopped. Check internet access and free space. Existing projects are safe.
echo For recovery put verified Python and wheel downloads in Offline beside this file.
echo See docs\GETTING_STARTED.md for details.
"%SystemRoot%\System32\choice.exe" /C RQ /M "Retry or quit"
if errorlevel 2 goto done
goto retry
:probe
if defined VF_PY exit /b
"%~1" -I -B -c "import sys,sysconfig;sys.exit(not(sys.implementation.name=='cpython' and 12<=sys.version_info.minor<=15 and sys.version_info.major==3 and sys.version_info.releaselevel=='final' and sysconfig.get_platform()=='win-amd64' and not sysconfig.get_config_var('Py_GIL_DISABLED')))" >nul 2>&1
if not errorlevel 1 set "VF_PY=%~1"
exit /b
:done
popd
endlocal
