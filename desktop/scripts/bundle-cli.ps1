#Requires -Version 5.1
# Build the self-contained CLI (PyInstaller onedir) that ships in the desktop app's resources.
# Mirrors bundle-cli.sh: build on each target OS/architecture, and never copy a developer's home, settings or
# credentials into the bundle.
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "../..")).Path
Set-Location -LiteralPath $root

$sources = @(
    "desktop/bundle_entry.py"
)
$arguments = @(
    "--noconfirm", "--clean", "--onedir", "--name", "freehand",
    "--distpath", "desktop/runtime",
    "--workpath", "desktop/.pyinstaller",
    "--specpath", "desktop/.pyinstaller",
    "--collect-all", "freehand",
    "--collect-all", "anthropic",
    "--collect-all", "prompt_toolkit",
    "--collect-all", "rich",
    "--hidden-import", "freehand.terminal_child",
    "--hidden-import", "freehand.__main__",
    # -X utf8: a PyInstaller build ignores PYTHONUTF8, so UTF-8 mode is fixed into the bootloader instead.
    "--python-option", "X utf8"
) + $sources

function Get-ApplicationPath {
    param([string]$Name)
    $command = Get-Command -Name $Name -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($command) { return $command.Source }
    return $null
}

# uv first (CI and uv users), then the directory uv's own installer uses, then the Python that has PyInstaller.
$uv = Get-ApplicationPath "uv"
if (-not $uv -and $env:USERPROFILE) {
    $candidate = Join-Path $env:USERPROFILE ".local/bin/uv.exe"
    if (Test-Path -LiteralPath $candidate) { $uv = $candidate }
}

if ($uv) {
    & $uv run --with pyinstaller pyinstaller @arguments
} else {
    $python = Get-ApplicationPath "python"
    if (-not $python) { $python = Get-ApplicationPath "python3" }
    if (-not $python) {
        throw ("Neither uv nor Python was found. Install uv (https://docs.astral.sh/uv/) " +
            "or Python 3.11+ with PyInstaller (python -m pip install pyinstaller).")
    }
    & $python -c "import PyInstaller" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller is not installed for $python. Run: $python -m pip install pyinstaller"
    }
    & $python -m PyInstaller @arguments
}
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$exe = Join-Path $root "desktop/runtime/freehand/freehand.exe"
if (-not (Test-Path -LiteralPath $exe)) { throw "PyInstaller finished without building $exe" }

# The bundled CLI must run on its own with an empty home, as the smoke test in bundle-cli.sh does.
$smokeHome = Join-Path ([System.IO.Path]::GetTempPath()) ("freehand-bundle-" + [Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $smokeHome -Force | Out-Null
$previousHome = $env:FREEHAND_HOME
$status = 0
try {
    $env:FREEHAND_HOME = $smokeHome
    & $exe --version
    $status = $LASTEXITCODE
} finally {
    $env:FREEHAND_HOME = $previousHome
    Remove-Item -LiteralPath $smokeHome -Recurse -Force -ErrorAction SilentlyContinue
}
if ($status -ne 0) { exit $status }
