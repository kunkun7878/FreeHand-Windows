"""Acquire the PTY in a fresh interpreter, not a preexec_fn inside the threaded web server.

POSIX only: on Windows the integrated terminal runs the shell on a pseudo console (conpty.py) and never comes
through here, so the fcntl/termios calls below are reached only where they exist.
"""
from __future__ import annotations

import os
import sys


def main() -> None:
    if os.name != "posix":
        raise SystemExit("freehand.terminal_child is POSIX-only; Windows uses freehand.conpty.")
    import fcntl
    import termios
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)
    shell = sys.argv[-1]
    os.execv(shell, [shell, "-i"])


if __name__ == "__main__":
    main()
