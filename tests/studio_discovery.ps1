# Mock interpreter responses only. No installation or registry changes.
$ErrorActionPreference = 'Stop'
$root = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString('N'))
$scriptFile = Join-Path $PSScriptRoot '..\tools\Start-Studio.ps1'
$tokens = $errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($scriptFile,[ref]$tokens,[ref]$errors)
if ($errors) { throw $errors[0] }
foreach ($node in $ast.EndBlock.Statements) {
    if ($node -is [Management.Automation.Language.FunctionDefinitionAst]) {
        . ([scriptblock]::Create($node.Extent.Text))
    }
}
$seen = @{}
$script:calls = 0
function Invoke-StudioProbe($path) {
    $script:calls++
    $name = [IO.Path]::GetFileNameWithoutExtension($path)
    if ($name -eq 'broken') { throw 'unavailable' }
    $ver = if ($name -eq 'old') {'3.12.8'} elseif ($name -eq 'future') {'3.16.0'} else {'3.15.0'}
    $bits = if ($name -eq 'x86') {32} else {64}
    return (@{kind='cpython';bits=$bits;platform='win-amd64';version=$ver;env=$false;base=$path
              stable=($name -ne 'preview');gil=($name -ne 'threaded')} | ConvertTo-Json)
}
try {
    $paths = foreach ($name in 'future','broken','old','x86','preview','new','threaded','Microsoft\WindowsApps\python') {
        $path = Join-Path $root "$name.exe"
        [void][IO.Directory]::CreateDirectory((Split-Path $path))
        [IO.File]::WriteAllText($path,'')
        $path
    }
    $found = @(Get-StudioOptions ($paths+$paths))
    if ($found.Count -ne 2 -or $found[0].Version.Minor -ne 15 -or $found[1].Version.Minor -ne 12 -or $script:calls -ne 7) {
        throw 'Incorrect order, rejection or duplicate probing'
    }
    $Python = "$root\absent.exe"
    try { Select-StudioEnvironment; throw 'Missing override accepted' }
    catch { if ($_ -notmatch 'Invalid -Python selection') { throw } }
    $Python = ''
    function Find-StudioPython { return @() }
    try { Select-StudioEnvironment; throw 'Empty discovery accepted' }
    catch { if ($_ -notmatch 'python.org/downloads/windows') { throw } }
} finally {
    if ((Split-Path $root -Leaf) -match '^[a-f0-9]{32}$' -and (Test-Path -LiteralPath $root)) {
        Remove-Item -LiteralPath $root -Recurse -Force
    }
}
