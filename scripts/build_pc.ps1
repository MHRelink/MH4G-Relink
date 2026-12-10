# Build the Windows launcher with all new downloads, caches and temporary files on D:.
[CmdletBinding()]
param(
    [string]$LLVM_MINGW = $env:LLVM_MINGW,
    [switch]$Pack
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if ([IO.Path]::GetPathRoot($repo) -ine 'D:\') { throw 'Keep this source tree and its build outputs on D:.' }
if (-not $LLVM_MINGW) { throw 'Set LLVM_MINGW or give -LLVM_MINGW with the D: path of llvm-mingw 20241217 UCRT x86_64.' }
$LLVM_MINGW = (Resolve-Path -LiteralPath $LLVM_MINGW).Path
if ([IO.Path]::GetPathRoot($LLVM_MINGW) -ine 'D:\') { throw 'Keep the compiler toolchain on D:.' }
if (-not (Test-Path -LiteralPath (Join-Path $LLVM_MINGW 'bin\x86_64-w64-mingw32-clang.exe') -PathType Leaf)) {
    throw 'The LLVM_MINGW directory must contain bin\x86_64-w64-mingw32-clang.exe.'
}

$commands = @{}
foreach ($name in @('CMAKE', 'NINJA', 'PYTHON')) {
    $configured = [Environment]::GetEnvironmentVariable($name, 'Process')
    $fallback = if ($name -eq 'PYTHON') { 'python' } else { $name.ToLowerInvariant() }
    $command = Get-Command $(if ($configured) { $configured } else { $fallback }) -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $command) { throw "Missing $fallback. Install it on D: and add it to PATH, or set $name to an existing executable." }
    $commands[$name] = $command.Source
}
& $commands.PYTHON -c 'import sys; sys.exit(sys.version_info < (3, 10))'
if ($LASTEXITCODE -ne 0) { throw 'A working Python 3.10+ is required.' }
$bashCommand = Get-Command bash -CommandType Application -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike '*\Windows\System32\*' } | Select-Object -First 1
$bash = if ($bashCommand) { $bashCommand.Source } else { '' }
if (-not $bash) {
    foreach ($candidate in @('D:\Tools\msys64\usr\bin\bash.exe', 'C:\Program Files\Git\bin\bash.exe')) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { $bash = $candidate; break }
    }
}
if (-not $bash) { throw 'Git Bash or MSYS2 Bash is required. Install it on D: or add an existing installation to PATH.' }

$locations = @{
    TEMP = 'D:\Temp\Codex\mh4g-pc'
    TMP = 'D:\Temp\Codex\mh4g-pc'
    TMPDIR = 'D:\Temp\Codex\mh4g-pc'
    PIP_CACHE_DIR = 'D:\Caches\Codex\pip'
    PYTHONPYCACHEPREFIX = 'D:\Caches\Codex\python'
    ZIG_GLOBAL_CACHE_DIR = 'D:\Caches\Codex\zig\global'
    ZIG_LOCAL_CACHE_DIR = 'D:\Caches\Codex\zig\mh4g-pc'
    CLANG_MODULE_CACHE_PATH = 'D:\Caches\Codex\clang-modules'
}
$changes = @{
    LLVM_MINGW = $LLVM_MINGW.Replace('\', '/')
    CMAKE = $commands.CMAKE.Replace('\', '/')
    NINJA = $commands.NINJA.Replace('\', '/')
    PYTHON = $commands.PYTHON.Replace('\', '/')
    PACK = $(if ($Pack) { '1' } else { '0' })
    PATH = "$(Split-Path -Parent $bash);$(Split-Path -Parent $commands.CMAKE);$(Split-Path -Parent $commands.NINJA);$env:PATH"
}
$previous = @{}
try {
    foreach ($name in $locations.Keys) {
        New-Item -ItemType Directory -Path $locations[$name] -Force | Out-Null
        $changes[$name] = $locations[$name]
    }
    foreach ($name in $changes.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $changes[$name], 'Process')
    }
    & $bash (Join-Path $repo 'scripts\build_pc.sh').Replace('\', '/')
    if ($LASTEXITCODE -ne 0) { throw "Windows launcher build failed (exit $LASTEXITCODE)." }
    Write-Host "Built launcher: $repo\build\pc\MH4G-Relink"
    if ($Pack) { Write-Host "Launcher ZIP: $repo\build\pc\MH4G-Relink-PC-<version>.zip" }
} finally {
    foreach ($name in $previous.Keys) {
        if ($null -eq $previous[$name]) {
            Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
        } else {
            [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
        }
    }
}
