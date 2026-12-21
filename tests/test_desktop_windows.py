"""Windows packaging contracts: install.ps1, the PyInstaller bundle script and the NSIS/zip release assets."""
import json
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

BUNDLE_FLAGS = [
    "--noconfirm", "--clean", "--onedir", "--name", "freehand", "--distpath", "desktop/runtime",
    "--workpath", "desktop/.pyinstaller", "--specpath", "desktop/.pyinstaller",
    "--collect-all", "freehand", "--collect-all", "anthropic", "--collect-all", "prompt_toolkit",
    "--collect-all", "rich", "--hidden-import", "freehand.terminal_child",
    "--hidden-import", "freehand.__main__", "--python-option", "X utf8", "desktop/bundle_entry.py",
]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


@pytest.mark.parametrize("path", ["install.ps1", "desktop/scripts/bundle-cli.ps1"])
def test_powershell_scripts_are_ascii_without_a_bom_for_windows_powershell_51(path):
    # Windows PowerShell 5.1 reads a BOM-less script in the ANSI code page, so these stay ASCII (English comments).
    raw = (ROOT / path).read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert not raw.startswith(b"\xff\xfe")
    raw.decode("ascii")
    text = raw.decode("ascii")
    assert text.startswith("#Requires -Version 5.1\n")
    # Windows PowerShell 5.1 cannot parse the PowerShell 7 operators.
    assert " ?? " not in text and " && " not in text and " || " not in text


def test_install_ps1_installs_freehand_ai_with_uv_and_falls_back_to_pip():
    script = read("install.ps1")
    assert "$ErrorActionPreference = \"Stop\"" in script
    assert "param(" in script and "[string]$FromSource" in script and "[string]$Version" in script
    assert 'irm https://astral.sh/uv/install.ps1 | iex' in script
    assert "uv tool install --upgrade --python 3.12 $spec" in script
    assert '$spec = "$Package==$Version"' in script and '$Package = "freehand-ai"' in script
    assert "$env:FREEHAND_INSTALL_SPEC" in script
    assert "$python -m pip install --upgrade --user $spec" in script
    assert "& $exe --version" in script and "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }" in script
    assert "uv tool uninstall $Package" in script and "pip uninstall $Package" in script
    assert "$env:Path = " in script and "PATH" in script
    # the installer ends with `exit 1` on failure, so it runs in its own process and pip can still take over
    assert "$bootstrap -NoProfile -ExecutionPolicy Bypass -Command $code" in script

    # -FromSource wins over FREEHAND_INSTALL_SPEC, which wins over the pinned PyPI release.
    source = script.index("if (-not [string]::IsNullOrWhiteSpace($FromSource))")
    assert source < script.index("$env:FREEHAND_INSTALL_SPEC")
    assert source < script.index('$spec = "$Package==$Version"')


def test_bundle_cli_ps1_passes_the_same_pyinstaller_arguments_as_the_shell_script():
    shell = read("desktop/scripts/bundle-cli.sh")
    script = read("desktop/scripts/bundle-cli.ps1")
    joined = " ".join(shell.replace("\\", " ").replace(chr(34), "").split())
    assert " ".join(BUNDLE_FLAGS) in joined
    assert 'FREEHAND_HOME="$(mktemp -d)" desktop/runtime/freehand/freehand --version' in shell

    arguments = re.findall(r'"([^"]+)"', script.split("$arguments = @(", 1)[1].split(") + $sources", 1)[0])
    sources = re.findall(r'"([^"]+)"', script.split("$sources = @(", 1)[1].split(")", 1)[0])
    assert arguments + sources == BUNDLE_FLAGS
    assert "& $uv run --with pyinstaller pyinstaller @arguments" in script
    assert "& $python -m PyInstaller @arguments" in script
    assert "desktop/runtime/freehand/freehand.exe" in script
    assert "$env:FREEHAND_HOME = $smokeHome" in script and "& $exe --version" in script


def test_desktop_package_uses_the_platform_bundle_script_and_ships_windows_targets():
    package = json.loads(read("desktop/package.json"))
    assert package["scripts"]["bundle:cli"] == "node scripts/bundle-cli.js"
    assert "bundle:cli" in package["scripts"]["dist"]
    dispatcher = read("desktop/scripts/bundle-cli.js")
    assert "bundle-cli.ps1" in dispatcher and "bundle-cli.sh" in dispatcher
    assert 'process.platform === "win32"' in dispatcher

    assert package["build"]["win"] == {
        "icon": "build/icon.png",
        "target": ["nsis", "zip"],
        "artifactName": "Freehand-${version}-x64.${ext}",
    }
    assert package["build"]["nsis"] == {
        "oneClick": False,
        "perMachine": False,
        "allowToChangeInstallationDirectory": True,
        "artifactName": "Freehand-${version}-x64.${ext}",
    }
    assert package["build"]["extraResources"][0]["to"] == "freehand"
    assert package["freehandWinSigned"] is False
    # The update installer name, the NSIS artifact and the zip all use the same x64 naming scheme.
    updates = read("desktop/updates.js")
    assert 'if (platform === "win32" && arch === "x64") return [`Freehand-${version}-x64.exe`];' in updates
    assert 'metadata.freehandWinSigned === true' in read("desktop/main.js")


def test_release_matrix_builds_windows_installers_and_publishes_their_update_metadata():
    source = read(".github/workflows/desktop-release.yml")
    assert "os: [macos-15, macos-15-intel, ubuntu-24.04, windows-latest]" in source
    assert 'WIN_SIGNED: "false"' in source
    assert "desktop/dist/*.exe\n" in source and "desktop/dist/*.zip\n" in source
    assert '--config.extraMetadata.freehandWinSigned="$WIN_SIGNED"' in source
    assert "--config.win.forceCodeSigning=false" in source
    assert "npm run bundle:cli" in source
    assert "npx electron-builder --publish never $extra" in source
    assert "release-updates.js merge" in source and "release-updates.js publish" in source
    assert '"$RELEASE_CHANNEL" "$MAC_SIGNED" "$WIN_SIGNED"' in source
    # shell steps that use POSIX syntax ask for bash (Git Bash on windows-latest)
    assert "shell: bash" in source

    release = read("desktop/scripts/release-updates.js")
    assert "Freehand-${version}-x64.exe" in release and "Freehand-${version}-x64.zip" in release
    assert 'freehandWinSigned' in release and '"latest.yml"' in release


def test_workflows_pin_third_party_actions_to_full_commits_and_keep_read_only_permissions():
    for path in sorted(WORKFLOWS.glob("*.yml")):
        source = path.read_text(encoding="utf-8")
        assert re.search(r"(?m)^permissions:\n  contents: read\n", source), path.name
        for line in source.splitlines():
            stripped = line.strip()
            if stripped.startswith("- uses:") or stripped.startswith("uses:"):
                if "./.github/" in stripped:
                    continue
                assert re.search(r"uses:\s+[\w.-]+/[\w.-]+@[0-9a-f]{40}\b", stripped), (path.name, stripped)
