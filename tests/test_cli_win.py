"""The command line on Windows: ``--version``, ``doctor`` and ``-p`` reach the app instead of the old WSL2 gate.

Each subprocess runs ``python -m freehand`` with a clean environment (no PYTHONUTF8 / PYTHONIOENCODING) so the
startup path that has to make a Windows console UTF-8 is the one under test; stdout is decoded as UTF-8 because that
is what the port promises.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import freehand
from freehand import cli, session

WINDOWS = os.name == "nt"
SRC = Path(__file__).resolve().parents[1] / "src"
GATE_TEXT = "does not run natively on Windows"


def cli_env(**extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING", "FREEHAND_UTF8_DONE")}
    env["PYTHONPATH"] = os.pathsep.join([str(SRC), *(p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p)])
    env.update(extra)
    return env


def run_cli(*args: str, cwd: Path | None = None, timeout: int = 180, **extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "freehand", *args], cwd=str(cwd) if cwd else None,
                           env=cli_env(**extra), stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                           encoding="utf-8", errors="replace")


# ---- --version ----------------------------------------------------------------------------------------------------- #
def test_version_in_a_subprocess_exits_zero():
    result = run_cli("--version")
    assert result.returncode == 0, result.stderr
    assert freehand.__version__ in result.stdout


def test_version_through_main_raises_system_exit_zero():
    with pytest.raises(SystemExit) as caught:
        cli.main(["--version"])
    assert caught.value.code == 0


# ---- doctor -------------------------------------------------------------------------------------------------------- #
def test_doctor_runs_and_reports_its_checks():
    result = run_cli("doctor")
    assert result.returncode != 2, f"doctor was turned away:\n{result.stderr}"
    assert result.returncode in (0, 1), result.stderr          # 1 just means a check said no
    assert "doctor" in result.stdout.lower()
    assert GATE_TEXT not in result.stderr


def test_doctor_through_main_returns_a_real_status():
    assert cli.main(["doctor"]) in (0, 1)                        # in-process: the same command, same answer


# ---- the win32 gate is gone ---------------------------------------------------------------------------------------- #
@pytest.mark.skipif(not WINDOWS, reason="the WSL2 gate only existed on win32")
def test_print_mode_no_longer_sends_windows_users_to_wsl2():
    result = run_cli("-p", "hi", "--json")
    assert GATE_TEXT not in result.stderr and "WSL2" not in result.stderr


# ---- -p against the local fake provider (Q23) ---------------------------------------------------------------------- #
def test_print_mode_against_a_fake_provider(tmp_path, monkeypatch, capsys):
    from fakes import FakeResponses, say
    srv = FakeResponses([[say("the fake provider answered")]])
    try:
        session.save_setting("api_base", srv.url)
        monkeypatch.chdir(tmp_path)
        assert cli.main(["-p", "say hi", "--model", "test-model"]) == 0
    finally:
        srv.close()
    captured = capsys.readouterr()
    assert "the fake provider answered" in captured.out
    assert srv.requests and srv.requests[0]["model"] == "test-model"


@pytest.mark.slow
@pytest.mark.skipif(not WINDOWS, reason="slow acceptance run on the ported platform")
def test_print_mode_in_a_subprocess_against_a_fake_provider(tmp_path):
    """The Q23 acceptance command in the shape a person runs it: a fresh interpreter, a real session on disk."""
    from fakes import FakeResponses, say
    srv = FakeResponses([[say("printed by the fake provider")]])
    try:
        session.save_setting("api_base", srv.url)             # FREEHAND_HOME is the per-test temp home
        result = run_cli("-p", "say hi", "--model", "test-model", cwd=tmp_path, timeout=300)
    finally:
        srv.close()
    assert result.returncode == 0, f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    assert "printed by the fake provider" in result.stdout
    assert "say hi" in json.dumps(srv.requests[0]) or "say hi" in result.stderr + result.stdout
    assert srv.paths and srv.paths[0].endswith("/responses")
