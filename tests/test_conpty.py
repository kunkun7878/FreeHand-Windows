"""The integrated terminal on Windows: a real ConPTY (Win10 1809+) running the detected shell.

Everything here drives the public ``terminals.Terminal`` interface the web workbench uses (``write`` / ``read`` /
``resize`` / ``close``), so it checks what the product does rather than the ctypes plumbing. While
``freehand.conpty`` has not landed the whole module skips with that reason (see tests/windows_skips.md).
"""
from __future__ import annotations

import os
import time

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="ConPTY is the Windows console host; POSIX uses openpty")

if os.name == "nt":
    conpty = pytest.importorskip("freehand.conpty", reason="freehand.conpty has not landed yet (owner: terminal-conpty)")
    terminals = pytest.importorskip("freehand.terminals")


def wait_for(read, marker: str, timeout: float = 60.0) -> str:
    """Poll the terminal the way the web panel does until *marker* shows up in its output."""
    deadline = time.monotonic() + timeout
    seen = ""
    while time.monotonic() < deadline:
        snapshot = read()
        seen = snapshot.get("output") or ""
        if marker in seen:
            return seen
        if snapshot.get("exit") is not None:
            break
        time.sleep(0.1)
    raise AssertionError(f"{marker!r} never appeared in the terminal output:\n{seen!r}")


def test_a_conpty_terminal_runs_the_detected_shell(tmp_path):
    term = terminals.Terminal(tmp_path, "session")
    try:
        term.write("echo CONPTY_$(echo OK)\r")     # the typed line does not contain the marker; the shell makes it
        assert "CONPTY_OK" in wait_for(term.read, "CONPTY_OK")
    finally:
        term.close()


def test_resize_keeps_the_terminal_usable(tmp_path):
    term = terminals.Terminal(tmp_path, "session")
    try:
        term.resize(40, 132)
        term.write("echo RESIZED_$(echo YES)\r")
        assert "RESIZED_YES" in wait_for(term.read, "RESIZED_YES")
        snapshot = term.read()
        assert snapshot.get("exit") is None            # still running after the window changed size
    finally:
        term.close()


def test_close_ends_the_terminal(tmp_path):
    term = terminals.Terminal(tmp_path, "session")
    try:
        term.write("echo ALIVE_$(echo NOW)\r")
        wait_for(term.read, "ALIVE_NOW")
        term.close()
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and term.read().get("exit") is None:
            time.sleep(0.1)
        assert term.read().get("exit") is not None, "close() left the shell running"
    finally:
        try:
            term.close()
        except Exception:
            pass


def test_the_public_terminal_interface_is_still_the_posix_one(tmp_path):
    term = terminals.Terminal(tmp_path, "session")
    try:
        for name in ("write", "resize", "read", "close"):
            assert callable(getattr(term, name)), name
        assert term.read()["cwd"] == str(tmp_path)
    finally:
        term.close()


def test_non_ascii_output_arrives_as_utf8_text(tmp_path):
    """Q14: a Chinese command line must survive the round trip through ConPTY and the UTF-8 decoder."""
    term = terminals.Terminal(tmp_path, "session")
    try:
        term.write("echo UNI_中文_OK" + chr(13))
        assert "UNI_中文_OK" in wait_for(term.read, "UNI_中文_OK")
    finally:
        term.close()


def test_the_shell_starts_in_the_terminals_directory(tmp_path):
    term = terminals.Terminal(tmp_path, "session")
    try:
        term.write("pwd" + chr(13))
        assert tmp_path.name in wait_for(term.read, tmp_path.name)
    finally:
        term.close()


def test_writing_after_close_is_refused(tmp_path):
    term = terminals.Terminal(tmp_path, "session")
    try:
        term.write("echo BYE_$(echo NOW)" + chr(13))
        wait_for(term.read, "BYE_NOW")
        term.close()
        with pytest.raises(ValueError, match="exited"):
            term.write("echo more" + chr(13))
    finally:
        try:
            term.close()
        except Exception:
            pass


def test_conpty_exposes_the_public_class():
    assert hasattr(conpty, "ConPty")
    for name in ("write", "resize", "close"):
        assert hasattr(conpty.ConPty, name), name
