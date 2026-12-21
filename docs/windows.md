# Windows

Freehand runs natively on Windows x64 (Windows 10 version 1809 or later): the `freehand` command, `freehand web` and
the desktop installers are built from the same source as the macOS and Linux ones. WSL2 still runs it and is still
supported, but it is no longer required.

## Requirements

| What | Needed |
|---|---|
| Windows | 10 version 1809 (build 17763) or later, x64 |
| Shell | [Git for Windows](https://gitforwindows.org) (recommended), or PowerShell 7 / Windows PowerShell 5.1 |
| PowerShell | 5.1 or later, for `install.ps1` |
| Python | 3.10 or later, only when you install with `pip` or `uv` yourself |

Only x64 is built and tested. There is no Windows ARM64 build, and no 32-bit one.

The version requirement is the integrated terminal's: it runs on ConPTY, which Windows 10 1809 introduced. The CLI and
`freehand web` themselves do not need it.

## Install

In PowerShell:

```powershell
irm https://raw.githubusercontent.com/microsoft/FreeHand/main/install.ps1 | iex
```

Or from a checkout of this repository:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

The script does what `install.sh` does on macOS and Linux: it installs the `freehand-ai` release from
[PyPI](https://pypi.org/project/freehand-ai/) with [uv](https://docs.astral.sh/uv/) — installing uv itself with its
official installer when it is missing — and with `pip` when uv is not available. It then runs
`freehand --version`, and ends with a PATH hint when the command's directory is not on this shell's PATH yet, and
how to uninstall. `freehand update` upgrades the uv tool installation.

`-FromSource` installs a local checkout instead of the published release, which is what you want while changing
Freehand itself or installing a fork; a relative path is resolved against the script's own folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -FromSource C:\src\FreeHand
```

`-Version` installs another published release from PyPI (the default is the one this script ships with), and
`FREEHAND_INSTALL_SPEC` overrides the package spec when `-FromSource` is not given, as in `install.sh`.

If you already have Python 3.10+ or uv, install from [PyPI](https://pypi.org/project/freehand-ai/) directly:

```powershell
pip install freehand-ai
# or: uv tool install freehand-ai
```

## Shells

The model still has one tool named `bash`, and its description names the shell it actually runs. The shell is
detected once per session:

1. **Git Bash**, from [Git for Windows](https://gitforwindows.org): `bash.exe` on PATH, or under
   `%ProgramFiles%\Git\bin`, `%ProgramFiles(x86)%\Git\bin` or `%LOCALAPPDATA%\Programs\Git\bin`. Commands run as
   `bash -lc`, exactly as on macOS and Linux, so the model's shell instructions hold unchanged.
2. **PowerShell 7** (`pwsh`), when there is no Git Bash.
3. **Windows PowerShell 5.1** (`powershell`).

Every candidate is probed with a real command before it is used, so a `bash.exe` stub under `System32` or `WindowsApps`
is not mistaken for Git Bash. `FREEHAND_SHELL` overrides the order: `bash`, `pwsh` or `powershell` picks one, and an
absolute path picks a particular `bash.exe`.

When the fallback runs, the model's commands are **PowerShell**, not bash: `$env:NAME` rather than `$NAME`,
`$LASTEXITCODE` rather than `$?`, PowerShell's quoting and line rules. The tool description the model reads says so,
and installing Git for Windows is the way to get bash semantics.

With none of the three available the `bash` tool returns an error that names the missing shell and links to Git for
Windows. Freehand does not silently run commands in another shell.

## Integrated terminal

The terminal panel in `freehand web` and the desktop app runs a real pseudo-terminal through ConPTY (called from
`ctypes`, so there is no new dependency). **Windows Terminal** gives the best result: truecolor and the full range of
VT sequences, including the alternate screen, mouse reporting and the cursor-shape and title sequences the terminal
interface uses. The classic `conhost.exe` console window also works; a few sequences (notably some colors and
rendering of wide or combining characters) can look different there.

## Files and encoding

Settings, credentials, sessions, skills and snapshots live in `%USERPROFILE%\.freehand` — the same directory as
`~/.freehand` on macOS and Linux, so the terminal, `freehand web` and the desktop app share one set of them.
`FREEHAND_HOME` overrides it.

Freehand forces UTF-8 on Windows: it re-executes itself in UTF-8 mode (`PYTHONUTF8=1`) when it starts without it, and
commands it runs get `PYTHONUTF8=1` and `PYTHONIOENCODING=utf-8`. Commands run in PowerShell switch the console to the
UTF-8 code page (`chcp 65001`) and its output encoding first, so the model's output is UTF-8 rather than the system
code page.

## Desktop app

[GitHub Releases](https://github.com/microsoft/FreeHand/releases) publish two Windows x64 files beside the macOS and
Linux ones: an **NSIS installer** (`Freehand-<version>-x64.exe`) and a portable **zip** (`Freehand-<version>-x64.zip`).
Both include the CLI; no Python, uv or Node installation is needed. The installer installs for all users under
`C:\Program Files\Freehand` by default, lets you choose the directory and needs the administrator rights Windows
asks for when it starts. Uninstalling does not delete your sessions and credentials in `%USERPROFILE%\.freehand`.

**The Windows builds are not code signed.** Windows SmartScreen therefore stops the first run with a "Windows
protected your PC" prompt that names an unknown publisher. Choose **More info** and then **Run anyway**; the zip's
`Freehand.exe` gets the same prompt. This is expected for a preview build, not a sign that the file is wrong.

Updates use `electron-updater` against the same GitHub Releases feed as the other platforms. Only the NSIS installer
updates itself in place; a copy run from the zip is replaced by hand. Check for updates from **Settings → Help →
Check for updates**, as in [desktop/README.md](../desktop/README.md).

## Known limitations

- **PowerShell fallback is PowerShell.** Without Git for Windows the `bash` tool's commands use PowerShell syntax and
  rules; a command written for bash (`$VAR`, `[[ ... ]]`, POSIX pipelines, heredocs) can fail or mean something else.
  Install Git for Windows to get bash.
- **x64 only**, including the desktop installers. No Windows ARM64 build is published.
- **The old `conhost.exe` console renders some VT output differently** from Windows Terminal. The terminal interface
  is usable there; Windows Terminal is where it looks as it does on macOS and Linux.
- **Undo needs symlinks.** `/undo` and rewinding restore the folder from the per-turn snapshots in
  `~/.freehand/snapshots` (`%USERPROFILE%\.freehand\snapshots`). Windows lets an ordinary account create
  symbolic links only with **Developer Mode** on (Settings → System → For developers) or when Freehand runs
  as administrator. If a checkpoint holds a symbolic link that cannot be recreated, the restore stops before
  changing any file, with an error that names the setting and keeps the checkpoints; it does not fall back to a
  plain file.
- **`Ctrl-Z` does not suspend** in the interactive terminal: Windows has no `SIGTSTP`. Use another terminal window.
- **`"notify": "system"` rings the terminal bell on Windows.** The system notification is macOS-only; the bell works
  everywhere.
- **No Git Bash and no PowerShell** is reported by the `bash` tool as an error, not worked around.
- **`freehand acp` is not available on Windows.** Its JSON-RPC transport relies on POSIX non-blocking pipes
  and `select(2)` on them; the command exits with an explanation. Use WSL2 for an editor integration, or
  `freehand web`/the desktop app for the interface.

## Development and CI

The repository's development commands (`uv sync --extra dev`, `uv run pytest -q`) work in PowerShell as they do in a
POSIX shell; see [CONTRIBUTING.md](../CONTRIBUTING.md). Windows runs in CI as `core-windows` on `windows-latest` (the
non-browser suite, Python 3.11 in UTF-8 mode): the tests that need POSIX-only facilities are skipped there and
listed in [tests/windows_skips.md](../tests/windows_skips.md). See [ci.md](ci.md) for the job layout.
