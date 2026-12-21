"""User-operated PTYs. They do not send commands or output to the agent."""
from __future__ import annotations

import codecs
import os
import select
import signal
import struct
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from freehand.runtime import pylaunch

# Windows has no pty(7), but it has a pseudo console. conpty.py drives ConPTY through ctypes, standard library
# only, and hands back the shell's screen as the same byte stream the read loop below already knows how to keep.
# Whatever a caller touches - read/write/resize/close, and the `process` it polls for "still running" - is the same
# on both platforms; only how the bytes are produced differs.
if os.name == "nt":
    from freehand import conpty


class Terminal:
    def __init__(self, cwd: Path, owner: str) -> None:
        self.id, self.owner, self.cwd, self.name = uuid.uuid4().hex, owner, str(cwd), ""
        self.lock = threading.Lock()
        self.output, self.offset = "", 0
        self.started = time.time()
        self.pty: Any = None
        if os.name == "nt":
            self._start_windows(cwd)
            return
        import fcntl
        import termios
        self.fd, slave = os.openpty()
        try:
            os.set_blocking(self.fd, False)
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))
            shell = os.environ.get("SHELL") or "/bin/bash"
            env = {**os.environ, "TERM": "xterm-256color", "COLORTERM": "truecolor"}
            command = ([sys.executable, "__terminal__", shell] if getattr(sys, "frozen", False)
                       else pylaunch.module_command("freehand.terminal_child", shell))
            self.process = subprocess.Popen(command, cwd=cwd, stdin=slave, stdout=slave, stderr=slave,
                                            start_new_session=True, env=env)
        except BaseException:
            os.close(self.fd)
            raise
        finally:
            os.close(slave)
        threading.Thread(target=self._read, daemon=True, name="freehand-terminal").start()

    def _start_windows(self, cwd: Path) -> None:
        """Windows: a pseudo console (ConPTY) in place of both the pty and the child's subprocess.Popen.

        ConPTY runs the shell itself - there is no terminal_child.py in this path - and ConPty answers the two
        questions the POSIX side answers with a Popen: poll() and wait(). It is what `self.process` is here.
        """
        self.pty = conpty.ConPty(str(cwd), rows=30, cols=100)
        self.process = self.pty
        threading.Thread(target=self._read, daemon=True, name="freehand-terminal").start()

    def _read(self) -> None:
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        try:
            while True:
                data = self._next()
                if not data:
                    break
                with self.lock:
                    self.output += decoder.decode(data)
                    cut = max(0, len(self.output) - 1_000_000)
                    self.output = self.output[cut:]
                    self.offset += cut
        except OSError:
            pass
        finally:
            self.process.wait()
            self._release()

    def _next(self) -> bytes:
        """The next bytes the shell wrote: blocking, and b"" once there will never be any more."""
        if self.pty is not None:
            return self.pty.read(16384)
        while True:
            select.select([self.fd], [], [])
            try:
                return os.read(self.fd, 16384)
            except BlockingIOError:
                continue

    def _release(self) -> None:
        if self.pty is not None:
            self.pty.close()
        else:
            os.close(self.fd)

    def read(self, after: int = 0) -> dict[str, Any]:
        with self.lock:
            return {"id": self.id, "cwd": self.cwd, "owner": self.owner, "started": self.started, "name": self.name,
                    "output": self.output[max(0, after - self.offset):], "reset": after < self.offset,
                    "cursor": self.offset + len(self.output), "exit": self.process.poll()}

    def write(self, text: str) -> None:
        if self.process.poll() is not None:
            raise ValueError("This terminal has exited. Start a new terminal.")
        data = text.encode()
        if len(data) > 65536:
            raise ValueError("Terminal input is limited to 64 KB.")
        if self.pty is not None:
            try:
                self.pty.write(data, timeout=2)
            except TimeoutError:
                raise ValueError(
                    "Terminal input is blocked; only part of the paste may have been accepted.") from None
            except OSError:
                raise ValueError("This terminal has closed.") from None
            return
        deadline = time.monotonic() + 2
        while data:
            if time.monotonic() >= deadline:
                raise ValueError("Terminal input is blocked; only part of the paste may have been accepted.")
            try:
                data = data[os.write(self.fd, data):]
            except BlockingIOError:
                select.select([], [self.fd], [], 0.1)
            except OSError:
                raise ValueError("This terminal has closed.") from None

    def resize(self, rows: int, cols: int) -> None:
        if self.pty is not None:
            if self.process.poll() is None:
                self.pty.resize(max(2, min(rows, 200)), max(10, min(cols, 500)))
            return
        import fcntl
        import termios
        if self.process.poll() is None:
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ,
                        struct.pack("HHHH", max(2, min(rows, 200)), max(10, min(cols, 500)), 0, 0))
            os.killpg(self.process.pid, signal.SIGWINCH)

    def close(self) -> None:
        if self.pty is not None:
            self.pty.close()            # Windows has no SIGHUP to send: this terminates the tree and the console
            return
        if self.process.poll() is not None:
            return
        try:
            os.killpg(self.process.pid, signal.SIGHUP)
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait(timeout=2)
        except ProcessLookupError:
            pass
