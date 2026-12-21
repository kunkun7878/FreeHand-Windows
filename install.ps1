#Requires -Version 5.1
<#
.SYNOPSIS
Installs Freehand on Windows and puts the `freehand` command on PATH.

.DESCRIPTION
Freehand is installed as the freehand-ai package with uv when uv is available (or installed with its official
installer), and with pip otherwise. Run the script again, or `freehand update`, to upgrade.

.PARAMETER FromSource
Install from a local checkout of this repository instead of PyPI, for example:
    .\install.ps1 -FromSource .
When -FromSource is not given, FREEHAND_INSTALL_SPEC overrides the package spec, as in install.sh.

.PARAMETER Version
The freehand-ai release installed from PyPI. Defaults to 0.1.6.

.EXAMPLE
powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1
#>
[CmdletBinding()]
param(
    [string]$FromSource = "",
    [string]$Version = "0.1.6"
)

$ErrorActionPreference = "Stop"
$Package = "freehand-ai"
$callerPath = $env:Path     # the PATH of the shell that ran this, which is where `freehand` is typed next

function Get-ApplicationPath {
    param([string]$Name)
    $command = Get-Command -Name $Name -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($command) { return $command.Source }
    return $null
}

function Test-OnPath {
    param([string]$Directory, [string]$PathValue)
    if ([string]::IsNullOrWhiteSpace($Directory)) { return $false }
    $wanted = $Directory.Trim().Trim('"').TrimEnd('\')
    foreach ($entry in ($PathValue -split ';')) {
        if ($entry.Trim().Trim('"').TrimEnd('\') -ieq $wanted) { return $true }
    }
    return $false
}

function Resolve-SourcePath {
    param([string]$Path)
    $candidates = @($Path)
    if (-not [System.IO.Path]::IsPathRooted($Path) -and $PSScriptRoot) {
        $candidates += (Join-Path $PSScriptRoot $Path)
    }
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate -PathType Container) {
            return (Resolve-Path -LiteralPath $candidate).Path
        }
    }
    throw "The -FromSource path was not found: $Path"
}

# What to install: a local checkout, FREEHAND_INSTALL_SPEC (as in install.sh), or the pinned PyPI release.
if (-not [string]::IsNullOrWhiteSpace($FromSource)) {
    $spec = Resolve-SourcePath -Path $FromSource
} elseif (-not [string]::IsNullOrWhiteSpace($env:FREEHAND_INSTALL_SPEC)) {
    $spec = $env:FREEHAND_INSTALL_SPEC
} else {
    $spec = "$Package==$Version"
}

function Add-UvToPath {
    # uv's installer writes uv.exe to these directories and adds them to PATH for new shells only.
    $dirs = @()
    if ($env:XDG_BIN_HOME) { $dirs += $env:XDG_BIN_HOME }
    if ($env:XDG_DATA_HOME) { $dirs += (Join-Path $env:XDG_DATA_HOME "..\bin") }
    if ($env:USERPROFILE) { $dirs += (Join-Path $env:USERPROFILE ".local\bin") }
    foreach ($dir in $dirs) {
        if ((Test-Path -LiteralPath (Join-Path $dir "uv.exe")) -and -not (Test-OnPath $dir $env:Path)) {
            $env:Path = "$dir;$env:Path"
        }
    }
}

function Find-Uv {
    $found = Get-ApplicationPath "uv"
    if ($found) { return $found }
    Write-Host "Installing uv (https://docs.astral.sh/uv/), which manages Freehand's Python environment..."
    # The official installer ends with `exit 1` on failure, which would end this script too, so run it in its own
    # process; that process's exit code says whether uv was installed. The exact one-line bootstrap is unchanged.
    $bootstrap = Join-Path $PSHOME "powershell.exe"
    if (-not (Test-Path -LiteralPath $bootstrap)) { $bootstrap = Join-Path $PSHOME "pwsh.exe" }
    $code = 'irm https://astral.sh/uv/install.ps1 | iex'
    & $bootstrap -NoProfile -ExecutionPolicy Bypass -Command $code | Out-Host
    if ($LASTEXITCODE -ne 0) { Write-Host "The uv installer failed with exit code $LASTEXITCODE." }
    Add-UvToPath
    return (Get-ApplicationPath "uv")
}
$uv = Find-Uv
$binDir = $null
$usedUv = $false
$python = $null

if ($uv) {
    $usedUv = $true
    & $uv tool install --upgrade --python 3.12 $spec
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    $binDir = (& $uv tool dir --bin | Select-Object -First 1)
    if ([string]::IsNullOrWhiteSpace($binDir)) { $binDir = Join-Path $env:USERPROFILE ".local\bin" }
    $binDir = $binDir.Trim()
} else {
    $python = Get-ApplicationPath "python"
    if (-not $python) { $python = Get-ApplicationPath "python3" }
    if (-not $python) {
        throw ("Neither uv nor Python 3 is available. Install uv (https://docs.astral.sh/uv/) " +
            "or Python 3.11+ and run this script again.")
    }
    Write-Host "Installing $Package with pip ($python)..."
    & $python -m pip install --upgrade --user $spec
    $userInstall = ($LASTEXITCODE -eq 0)
    if (-not $userInstall) {
        # --user is refused inside a virtual environment; install into the interpreter's own environment then.
        & $python -m pip install --upgrade $spec
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    $scheme = "nt"
    if ($userInstall) { $scheme = "nt_user" }
    $scripts = ""
    try {
        $scripts = (& $python -c "import sysconfig; print(sysconfig.get_path('scripts', '$scheme'))" |
            Select-Object -First 1)
    } catch {
        $scripts = ""
    }
    if ([string]::IsNullOrWhiteSpace($scripts)) {
        if ($userInstall) { $scripts = Join-Path $env:APPDATA "Python\Scripts" }
        else { $scripts = Split-Path -Parent $python }
    }
    $binDir = $scripts.ToString().Trim()
}

# The uv tool shims and pip's console scripts both put `freehand` in the bin directory found above.
$exe = $null
if ($binDir) {
    foreach ($name in @("freehand.exe", "freehand.cmd", "freehand.bat", "freehand")) {
        $candidate = Join-Path $binDir $name
        if (Test-Path -LiteralPath $candidate) { $exe = $candidate; break }
    }
}
if (-not $exe) { $exe = Get-ApplicationPath "freehand" }
if (-not $exe) {
    throw ("Freehand was installed but the 'freehand' command was not found in '$binDir'. " +
        "Open a new terminal and run: freehand --version")
}

& $exe --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Freehand is installed. Next:"
if ($binDir -and -not (Test-OnPath $binDir $callerPath)) {
    Write-Host "  `$env:Path = `"$binDir;`$env:Path`"     # or open a new terminal: $binDir is not on this shell's PATH yet"
}
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($binDir -and -not (Test-OnPath $binDir $userPath)) {
    Write-Host "  Add $binDir to your user PATH in System Properties > Environment Variables to keep it for new terminals."
}
Write-Host "  freehand login      # Continue with ChatGPT (or an API key: freehand login openai | anthropic)"
Write-Host "  cd your\project; freehand"
Write-Host ""
if ($usedUv) {
    Write-Host "To uninstall: uv tool uninstall $Package"
} else {
    Write-Host "To uninstall: `"$python`" -m pip uninstall $Package"
}
