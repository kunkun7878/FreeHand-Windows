"""The Windows portability layer: shell detection, argv shapes, Job Object trees, UTF-8 mode.

Detection order and forced backends are tested against the three finders so the order is pinned without depending on
what is installed; the real shells are exercised separately by ``popen_shell`` / ``kill_tree``.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

from freehand import winplat

WINDOWS = os.name == "nt"


@pytest.fixture(autouse=True)
def fresh_detect_cache():
    winplat.detect_shell.cache_clear()
    yield
    winplat.detect_shell.cache_clear()


def shell(kind: str, path: str) -> winplat.Shell:
    return winplat.Shell(kind, path)


def fake_finders(monkeypatch, *, bash=None, pwsh=None, powershell=None, calls=None):
    """Replace the three finders so a test can see which one detect_shell() reached for."""
    found = {"bash": bash, "pwsh": pwsh, "powershell": powershell}

    def finder(name):
        def find():
            if calls is not None:
                calls.append(name)
            return found[name]
        return find

    monkeypatch.setattr(winplat, "_find_bash", finder("bash"))
    monkeypatch.setattr(winplat, "_find_pwsh", finder("pwsh"))
    monkeypatch.setattr(winplat, "_find_windows_powershell", finder("powershell"))


BASH = "C:/Program Files/Git/bin/bash.exe"
PWSH = "C:/Program Files/PowerShell/7/pwsh.exe"
PS5 = "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"


# ---- detection order (Q5/Q6) --------------------------------------------------------------------------------------- #
def test_windows_detection_prefers_git_bash(monkeypatch):
    monkeypatch.setattr(winplat, "IS_WIN", True)
    monkeypatch.delenv("FREEHAND_SHELL", raising=False)
    calls = []
    fake_finders(monkeypatch, bash=shell("bash", BASH), pwsh=shell("pwsh", PWSH),
                 powershell=shell("powershell", PS5), calls=calls)
    assert winplat.detect_shell() == shell("bash", BASH)
    assert calls == ["bash"]                 # finding Git Bash is the end of the search


def test_windows_detection_falls_back_to_pwsh7(monkeypatch):
    monkeypatch.setattr(winplat, "IS_WIN", True)
    monkeypatch.delenv("FREEHAND_SHELL", raising=False)
    calls = []
    fake_finders(monkeypatch, pwsh=shell("pwsh", PWSH), powershell=shell("powershell", PS5), calls=calls)
    assert winplat.detect_shell() == shell("pwsh", PWSH)
    assert calls == ["bash", "pwsh"]


def test_windows_detection_falls_back_to_windows_powershell(monkeypatch):
    monkeypatch.setattr(winplat, "IS_WIN", True)
    monkeypatch.delenv("FREEHAND_SHELL", raising=False)
    calls = []
    fake_finders(monkeypatch, powershell=shell("powershell", PS5), calls=calls)
    assert winplat.detect_shell() == shell("powershell", PS5)
    assert calls == ["bash", "pwsh", "powershell"]


def test_windows_detection_reports_no_shell_when_every_candidate_fails(monkeypatch):
    monkeypatch.setattr(winplat, "IS_WIN", True)
    monkeypatch.delenv("FREEHAND_SHELL", raising=False)
    fake_finders(monkeypatch)
    assert winplat.detect_shell() is None       # the bash tool turns this into the Q6 error, not a silent fallback


@pytest.mark.parametrize("forced,expected,calls", [
    ("pwsh", "pwsh", ["pwsh"]),
    ("powershell", "powershell", ["powershell"]),
    ("bash", "bash", ["bash"]),
    (" PWSH ", "pwsh", ["pwsh"]),               # env values are stripped and case-folded
])
def test_freehand_shell_pins_one_backend(monkeypatch, forced, expected, calls):
    monkeypatch.setattr(winplat, "IS_WIN", True)
    monkeypatch.setenv("FREEHAND_SHELL", forced)
    seen = []
    fake_finders(monkeypatch, bash=shell("bash", BASH), pwsh=shell("pwsh", PWSH),
                 powershell=shell("powershell", PS5), calls=seen)
    assert winplat.detect_shell().kind == expected
    assert seen == calls                        # the backends above it are not even probed


def test_an_unknown_freehand_shell_value_falls_back_to_auto_detection(monkeypatch):
    monkeypatch.setattr(winplat, "IS_WIN", True)
    monkeypatch.setenv("FREEHAND_SHELL", "cmd")
    calls = []
    fake_finders(monkeypatch, pwsh=shell("pwsh", PWSH), calls=calls)
    assert winplat.detect_shell().kind == "pwsh"
    assert calls == ["bash", "pwsh"]


@pytest.mark.skipif(WINDOWS, reason="POSIX keeps the upstream bash contract")
def test_posix_detection_is_always_bash(monkeypatch):
    monkeypatch.setenv("FREEHAND_SHELL", "pwsh")     # ignored off Windows: there is only one shell contract
    assert winplat.detect_shell().kind == "bash"


@pytest.mark.parametrize("kind,words", [
    ("bash", ("bash", "Windows")),
    ("pwsh", ("PowerShell 7",)),
    ("powershell", ("Windows PowerShell",)),
])
def test_shell_labels_name_the_real_backend(kind, words):
    label = winplat.Shell(kind, "x").label
    assert all(word in label for word in words)


# ---- candidate filtering and the probe ----------------------------------------------------------------------------- #
@pytest.mark.skipif(not WINDOWS, reason="the Git for Windows / WSL stub layout is Windows-only")
def test_wsl_stubs_are_not_mistaken_for_git_bash(monkeypatch, tmp_path):
    monkeypatch.setenv("SystemRoot", str(tmp_path / "Windows"))
    system32 = tmp_path / "Windows" / "System32" / "bash.exe"
    system32.parent.mkdir(parents=True)
    system32.write_bytes(b"")
    assert winplat._is_wsl_stub(str(system32))                  # the WSL bridge of Windows 10/11
    store = tmp_path / "Users" / "u" / "AppData" / "Local" / "Microsoft" / "WindowsApps" / "bash.exe"
    store.parent.mkdir(parents=True)
    store.write_bytes(b"")
    assert winplat._is_wsl_stub(str(store))                     # the Store alias
    assert not winplat._is_wsl_stub(r"C:\Program Files\Git\bin\bash.exe")


@pytest.mark.skipif(not WINDOWS, reason="Git for Windows install locations are Windows-only")
def test_bash_candidates_skip_the_wsl_stub_and_find_git(monkeypatch, tmp_path):
    program_files = tmp_path / "Program Files"
    git_bash = program_files / "Git" / "bin" / "bash.exe"
    git_bash.parent.mkdir(parents=True)
    git_bash.write_bytes(b"")
    windir = tmp_path / "Windows"
    stub = windir / "System32" / "bash.exe"
    stub.parent.mkdir(parents=True)
    stub.write_bytes(b"")
    monkeypatch.setenv("SystemRoot", str(windir))
    monkeypatch.setenv("ProgramFiles", str(program_files))
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path / "no-such-dir"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LocalAppData"))
    monkeypatch.delenv("FREEHAND_SHELL", raising=False)
    monkeypatch.setattr(shutil, "which", lambda name: str(stub) if name == "bash" else None)
    monkeypatch.chdir(tmp_path)                 # a probed shell must never write into the repository
    assert winplat._bash_candidates() == [str(git_bash)]


@pytest.mark.skipif(not WINDOWS, reason="Git for Windows install locations are Windows-only")
def test_freehand_shell_may_point_at_a_bash_executable(monkeypatch, tmp_path):
    custom = tmp_path / "custom" / "bash.exe"
    custom.parent.mkdir(parents=True)
    custom.write_bytes(b"")
    monkeypatch.setenv("FREEHAND_SHELL", str(custom))
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "no-such-dir"))
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path / "no-such-dir"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "no-such-dir"))
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.chdir(tmp_path)                 # nor when the probe looks at the current directory
    assert winplat._bash_candidates()[0] == str(custom)


def test_the_probe_believes_the_marker_and_not_the_exit_status_alone():
    assert winplat._probe([sys.executable, "-c", "print('freehand-shell-ok')"])
    assert not winplat._probe([sys.executable, "-c", "print('some other shell')"])
    assert not winplat._probe([sys.executable, "-c", "raise SystemExit(0)"])      # silent success is not a shell


# ---- argv shapes ---------------------------------------------------------------------------------------------------- #
def test_build_argv_keeps_the_upstream_bash_lc_contract():
    argv = winplat.build_argv(shell("bash", r"C:\Program Files\Git\bin\bash.exe"), "echo hi")
    assert argv == [r"C:\Program Files\Git\bin\bash.exe", "-lc", "echo hi"]


@pytest.mark.parametrize("kind", ["pwsh", "powershell"])
def test_build_argv_wraps_powershell_commands_in_utf8_and_an_exit_check(kind):
    command = 'Write-Output "héllo 你好"'
    argv = winplat.build_argv(shell(kind, rf"C:\shells\{kind}.exe"), command)
    assert argv[:4] == [rf"C:\shells\{kind}.exe", "-NoLogo", "-NoProfile", "-Command"]
    assert len(argv) == 5
    wrapped = argv[4]
    assert command in wrapped
    assert "chcp 65001" in wrapped                      # the console code page follows Python
    assert "UTF8" in wrapped or "Utf8" in wrapped       # and the .NET console streams are UTF-8
    assert wrapped.index("chcp 65001") < wrapped.index(command)
    assert wrapped.splitlines()[-1].strip() == "if ($null -ne $LASTEXITCODE) { exit $LASTEXITCODE }"
    # the exit check must sit on its own line, or a command ending in a comment would swallow it
    assert "\n" in wrapped


# ---- real shells: popen_shell and kill_tree ------------------------------------------------------------------------- #
def shell_or_skip() -> winplat.Shell:
    detected = winplat.detect_shell()
    if detected is None:
        pytest.skip("no usable shell on this machine (needs Git Bash, pwsh 7 or Windows PowerShell)")
    if not WINDOWS and not shutil.which(detected.path):
        pytest.skip(f"bash is not installed at {detected.path!r}")
    return detected


def test_popen_shell_runs_a_command_in_the_detected_shell(tmp_path):
    shell = shell_or_skip()
    proc = winplat.popen_shell(shell, "echo freehand-ok", cwd=str(tmp_path), stdout=subprocess.PIPE)
    try:
        out = proc.communicate(timeout=180)[0]
    finally:
        if proc.poll() is None:
            winplat.kill_tree(proc)
            proc.wait(timeout=30)
        if proc.stdout:
            proc.stdout.close()
    assert proc.returncode == 0, out
    assert b"freehand-ok" in out


def test_kill_tree_terminates_a_sleeping_shell(tmp_path):
    shell = shell_or_skip()
    proc = winplat.popen_shell(shell, "sleep 300", cwd=str(tmp_path), stdout=subprocess.PIPE)
    try:
        time.sleep(1)
        assert proc.poll() is None, "the shell should still be sleeping"
        winplat.kill_tree(proc)
        assert proc.wait(timeout=30) != 0
    finally:
        if proc.poll() is None:
            winplat.kill_tree(proc)
            proc.wait(timeout=30)
        if proc.stdout:
            proc.stdout.close()


@pytest.mark.skipif(not WINDOWS, reason="Job Objects are Windows-only")
def test_popen_shell_puts_the_child_in_a_job_object(tmp_path):
    shell = shell_or_skip()
    proc = winplat.popen_shell(shell, "echo freehand-job", cwd=str(tmp_path), stdout=subprocess.PIPE)
    try:
        job = getattr(proc, "_freehand_job", None)
        if job is None:
            pytest.skip("the OS refused a Job Object here; kill_tree falls back to taskkill")
        assert job.handle
        out = proc.communicate(timeout=180)[0]
        assert proc.returncode == 0 and b"freehand-job" in out
    finally:
        if proc.poll() is None:
            winplat.kill_tree(proc)
            proc.wait(timeout=30)
        if proc.stdout:
            proc.stdout.close()


# ---- UTF-8 mode (Q14) ----------------------------------------------------------------------------------------------- #
def test_ensure_utf8_mode_does_not_replay_a_test_process(monkeypatch):
    runs = []
    monkeypatch.setattr(winplat.subprocess, "run", lambda *a, **k: runs.append((a, k)))
    for name in ("PYTHONUTF8", "PYTHONIOENCODING", "FREEHAND_UTF8_DONE"):
        monkeypatch.delenv(name, raising=False)
    winplat.ensure_utf8_mode()
    assert runs == []                       # "pytest" is imported: replaying would restart the test runner
    if WINDOWS:
        assert os.environ["PYTHONUTF8"] == "1"
        assert os.environ["PYTHONIOENCODING"] == "utf-8"
    else:
        assert "PYTHONUTF8" not in os.environ and "PYTHONIOENCODING" not in os.environ   # a no-op on POSIX


def fake_windows_process(monkeypatch, *, orig_argv, executable=r"C:\Py\python.exe", frozen=False, argv=None,
                         environ=None, returncode=0, stdout=None, stderr=None):
    """Stand in for the interpreter this module would re-run, recording the replay instead of running it."""
    runs = []
    fake_sys = types.SimpleNamespace(
        modules={}, executable=executable, orig_argv=orig_argv, frozen=frozen, argv=argv or ["freehand"],
        flags=types.SimpleNamespace(utf8_mode=0), stdout=stdout, stderr=stderr)
    monkeypatch.setattr(winplat, "sys", fake_sys)
    monkeypatch.setattr(winplat.os, "environ", dict(environ or {}))
    monkeypatch.setattr(winplat.subprocess, "run",
                        lambda argv, env=None: runs.append((argv, env)) or types.SimpleNamespace(returncode=returncode))
    return runs, fake_sys


@pytest.mark.skipif(not WINDOWS, reason="the replay only runs on Windows")
def test_ensure_utf8_mode_replays_python_m_under_minus_x_utf8(monkeypatch):
    runs, _ = fake_windows_process(
        monkeypatch, orig_argv=[r"C:\Py\python.exe", "-m", "freehand", "doctor"], argv=["freehand", "doctor"],
        returncode=7)
    with pytest.raises(SystemExit) as caught:
        winplat.ensure_utf8_mode()
    assert caught.value.code == 7           # the replayed command's status becomes this process's status
    assert len(runs) == 1
    argv, env = runs[0]
    assert argv == [r"C:\Py\python.exe", "-X", "utf8", "-m", "freehand", "doctor"]
    assert env["PYTHONUTF8"] == "1" and env["PYTHONIOENCODING"] == "utf-8" and env["FREEHAND_UTF8_DONE"] == "1"


@pytest.mark.skipif(not WINDOWS, reason="the replay only runs on Windows")
def test_a_frozen_build_replays_itself_without_a_dash_x_flag(monkeypatch):
    runs, _ = fake_windows_process(
        monkeypatch, executable=r"C:\Freehandreehand.exe", frozen=True, orig_argv=[],
        argv=[r"C:\Freehandreehand.exe", "--version"], returncode=0)
    with pytest.raises(SystemExit) as caught:
        winplat.ensure_utf8_mode()
    assert caught.value.code == 0
    argv, env = runs[0]
    assert argv == [r"C:\Freehandreehand.exe", "--version"]      # an .exe has no -X flag to take
    assert env["PYTHONUTF8"] == "1"


@pytest.mark.skipif(not WINDOWS, reason="the replay only runs on Windows")
def test_a_console_script_shim_cannot_replay_so_it_only_reconfigures_stdio(monkeypatch):
    class Stream:
        def __init__(self):
            self.calls = []

        def reconfigure(self, **kwargs):
            self.calls.append(kwargs)

    out, err = Stream(), Stream()
    runs, fake_sys = fake_windows_process(
        monkeypatch, executable=r"C:\Py\python.exe", orig_argv=[r"C:\Py\Scriptsreehand.exe", "--version"],
        stdout=out, stderr=err)
    winplat.ensure_utf8_mode()                                       # returns: there is nothing to replay
    assert runs == []
    assert out.calls == [{"encoding": "utf-8", "errors": "replace"}]
    assert err.calls == [{"encoding": "utf-8", "errors": "replace"}]
    assert fake_sys is not None


@pytest.mark.skipif(not WINDOWS, reason="the replay only runs on Windows")
def test_ensure_utf8_mode_replays_at_most_once(monkeypatch):
    runs, _ = fake_windows_process(monkeypatch, orig_argv=[r"C:\Py\python.exe", "-m", "freehand"],
                                   environ={"FREEHAND_UTF8_DONE": "1", "PYTHONUTF8": "1"})
    winplat.ensure_utf8_mode()                                       # the child sees the marker and just runs
    assert runs == []


def test_child_env_adds_utf8_defaults_only_on_windows():
    source = {"PATH": "/usr/bin"}
    out = winplat.child_env(source)
    assert out is not source and out["PATH"] == "/usr/bin"
    if WINDOWS:
        assert out["PYTHONUTF8"] == "1" and out["PYTHONIOENCODING"] == "utf-8"
    else:
        assert out == {"PATH": "/usr/bin"}


def test_child_env_keeps_values_the_caller_chose():
    source = {"PYTHONUTF8": "0", "PYTHONIOENCODING": "latin-1"}
    out = winplat.child_env(source)
    assert out == source
