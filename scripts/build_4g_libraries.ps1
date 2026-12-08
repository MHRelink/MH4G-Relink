# Build this verified MH4G dump into separate Windows x64 and Android ARM64 code libraries.
[CmdletBinding()]
param(
    [ValidateSet('PC', 'Android', 'Both')][string]$Target = 'Both',
    [string]$Game = 'D:\BaiduNetdiskDownload\4G\MH4GV2.cci',
    [string]$Update = '',
    [string]$Compiler = '',
    [ValidateRange(1, 256)][int]$Jobs = [Math]::Max(1, [Math]::Min(256, [Environment]::ProcessorCount - 1)),
    [switch]$TranslateOnly
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if ([IO.Path]::GetPathRoot($repo) -ine 'D:\') { throw 'Keep this source tree and its build outputs on D:.' }
$mh4n = Join-Path $repo 'mh4n'
$tool = Join-Path $mh4n 'tools\build_game.py'
$buildRoot = Join-Path $repo 'build\mh4g'
if (-not (Test-Path -LiteralPath $Game -PathType Leaf)) { throw "Game file not found: $Game" }
$Game = (Resolve-Path -LiteralPath $Game).Path
if (-not $Update) {
    $updates = @(Get-ChildItem -LiteralPath (Split-Path -Parent $Game) -File -Filter '*.cia')
    if ($updates.Count -ne 1) { throw 'Give -Update explicitly: the game folder must contain exactly one update .cia.' }
    $Update = $updates[0].FullName
}
if (-not (Test-Path -LiteralPath $Update -PathType Leaf)) { throw "Update file not found: $Update" }
$Update = (Resolve-Path -LiteralPath $Update).Path
if ($Compiler) {
    if (-not (Test-Path -LiteralPath $Compiler -PathType Leaf)) { throw "Compiler not found: $Compiler" }
    $Compiler = (Resolve-Path -LiteralPath $Compiler).Path
}
$pythonCommand = Get-Command python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $pythonCommand) { throw 'Python 3.10+ is required. Use an existing Python, or install it on D: and add it to PATH.' }
$python = $pythonCommand.Source
& $python -c 'import sys; sys.exit(sys.version_info < (3, 10))'
if ($LASTEXITCODE -ne 0) { throw 'A working Python 3.10+ is required.' }

$locations = @{
    TEMP = 'D:\Temp\Codex\mh4g-build'
    TMP = 'D:\Temp\Codex\mh4g-build'
    TMPDIR = 'D:\Temp\Codex\mh4g-build'
    PIP_CACHE_DIR = 'D:\Caches\Codex\pip'
    PYTHONPYCACHEPREFIX = 'D:\Caches\Codex\python'
    ZIG_GLOBAL_CACHE_DIR = 'D:\Caches\Codex\zig\global'
    ZIG_LOCAL_CACHE_DIR = 'D:\Caches\Codex\zig\mh4g'
    CLANG_MODULE_CACHE_PATH = 'D:\Caches\Codex\clang-modules'
}
$previous = @{}
try {
    foreach ($name in $locations.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        New-Item -ItemType Directory -Path $locations[$name] -Force | Out-Null
        [Environment]::SetEnvironmentVariable($name, $locations[$name], 'Process')
    }
    New-Item -ItemType Directory -Path $buildRoot -Force | Out-Null
    $preflight = @'
import hashlib
from pathlib import Path
import sys

root, game, update, work = map(Path, sys.argv[1:])
sys.path.insert(0, str(root / 'tools'))
import codebin2elf
import exheader
import extract_ncch
import game_version
import version_map

versions = game_version.load_versions(str(root / 'config/versions.json'))
for label, source, key, program in (
    ('base', game, 'jpn_mh4g_base_cn', 0x000400000011D700),
    ('update', update, 'jpn_mh4g_v120_cn', 0x0004000E0011D700),
):
    expected = game_version.find(key, versions)
    with source.open('rb') as f:
        kind = extract_ncch.detect(f)
        if kind == 'ncsd':
            offset, _ = extract_ncch.ncsd_partition0(f)
        elif kind == 'cia':
            content = extract_ncch.cia_content0(f)
            if content.encrypted:
                raise SystemExit(f'{label}: CIA content is encrypted')
            offset = content.offset
        else:
            offset = 0
        ncch = extract_ncch.parse_ncch(f, offset)
        if ncch.program_id != program:
            raise SystemExit(f'{label}: title {ncch.program_id:016X}, expected {program:016X}')
    dest = work / label
    extract_ncch.extract(str(source), str(dest))
    header_bytes = (dest / 'exheader.bin').read_bytes()
    header = exheader.parse(header_bytes)
    code = codebin2elf.load_code(header, (dest / 'code.bin').read_bytes())
    digest = hashlib.sha1(code).hexdigest()
    if game_version.by_code(code, versions) != expected:
        raise SystemExit(f'{label}: unsupported code SHA-1 {digest}; expected {key}')
    if expected.get('exheader_sci_sha1') and hashlib.sha1(header_bytes[:exheader.SCI_SIZE]).hexdigest() != expected['exheader_sci_sha1']:
        raise SystemExit(f'{label}: exheader SCI does not match {key}')
    if label == 'update':
        mapping = root / expected.get('shifts', '')
        if not expected.get('shifts') or not mapping.is_file():
            raise SystemExit(f'{key}: verified address map is missing; cannot build this version')
        version_map.Shifts.load(str(mapping))
    print(f'Validated {label}: {key}, code SHA-1 {digest}', flush=True)
'@
    $preflightPath = Join-Path $locations.TEMP 'validate_mh4g.py'
    [IO.File]::WriteAllText($preflightPath, $preflight, (New-Object Text.UTF8Encoding $false))
    $preflightArgs = @($preflightPath, $mh4n, $Game, $Update, (Join-Path $buildRoot 'validated'))
    & $python @preflightArgs
    if ($LASTEXITCODE -ne 0) { throw "MH4G input/map validation failed (exit $LASTEXITCODE)." }

    $targets = if ($Target -eq 'Both') { @('PC', 'Android') } else { @($Target) }
    foreach ($platform in $targets) {
        $out = Join-Path $buildRoot $platform.ToLowerInvariant()
        $pyArgs = @($tool, '--profile', 'mh4g', '--dump', $Update, '--romfs', $Game, '--out', $out, '--no-mods', '--jobs', "$Jobs")
        if ($platform -eq 'PC') { $pyArgs += '--pc' } else { $pyArgs += @('--android', '--native') }
        if ($TranslateOnly) {
            $pyArgs += '--translate-only'
        } elseif ($Compiler) {
            $pyArgs += @('--cc', $Compiler)
        } else {
            $pyArgs += '--fetch-compiler'
        }
        Write-Host "MH4G $platform -> $out"
        & $python @pyArgs
        if ($LASTEXITCODE -ne 0) { throw "MH4G $platform build failed (exit $LASTEXITCODE)." }
        if ($TranslateOnly) {
            Write-Host "Translation complete: $out\recomp\src (no library was compiled)."
            continue
        }
        $libraryName = if ($platform -eq 'PC') { 'mh4g_code_native.dll' } else { 'libmh4g_code_native.so' }
        $library = Join-Path $out ("recomp\" + $platform.ToLowerInvariant() + "\" + $libraryName)
        $id = [IO.Path]::ChangeExtension($library, '.id')
        if (-not (Test-Path -LiteralPath $library -PathType Leaf) -or -not (Test-Path -LiteralPath $id -PathType Leaf)) {
            throw "The build did not produce its library and .id pair: $library"
        }
        Write-Host "Built Japanese game code: $library"
        Write-Host "Matching id: $id"
    }
} finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
}
