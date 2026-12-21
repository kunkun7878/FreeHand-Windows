"""Removing what Freehand manages, and only that: a path is taken apart from a trusted root one name at a time, and
no symbolic link (or Windows reparse point) on the way is followed. Standard library only."""
from __future__ import annotations

import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any


class OutsideRoot(OSError):
    """The path is not, without following links, a real entry under its root."""


def _is_link(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_reparse_tag", 0))


def check_within(root: Path, path: Path, *, allow_root: bool = False) -> Path:
    """*path* when it lies under *root* through real directories only (neither *root* nor any folder between them is a
    link). The last name itself may be anything; it is not followed. Raises OutsideRoot otherwise."""
    given = Path(os.path.abspath(root))
    try:
        relative = Path(os.path.abspath(path)).relative_to(given)
    except ValueError:
        raise OutsideRoot(f"{path} is outside {root}") from None
    if not relative.parts and not allow_root:
        raise OutsideRoot(f"{path} is the root itself")
    if any(part in ("..", "") for part in relative.parts):
        raise OutsideRoot(f"{path} is not a plain path under {root}")
    # The root is the person's choice (a folder opened through a link is fine): it is resolved once, and everything
    # below it is checked without following anything.
    root = Path(os.path.realpath(given))
    if not root.is_dir():
        raise OutsideRoot(f"{root} is not a directory")
    current = root
    for part in relative.parts[:-1]:
        current = current / part
        try:
            info = os.lstat(current)
        except FileNotFoundError:
            break                                    # nothing further down exists yet, so nothing there is a link
        if _is_link(info) or not stat.S_ISDIR(info.st_mode):
            raise OutsideRoot(f"{current} is a link or not a directory")
    return root.joinpath(*relative.parts)


def make_parents(root: Path, path: Path) -> None:
    """Create the missing folders above *path*, below *root*, refusing any link on the way."""
    path = check_within(root, path)
    real = Path(os.path.realpath(root))
    current = real
    for part in path.relative_to(real).parts[:-1]:
        current = current / part
        try:
            os.mkdir(current)
        except FileExistsError:
            info = os.lstat(current)
            if _is_link(info) or not stat.S_ISDIR(info.st_mode):
                raise OutsideRoot(f"{current} is a link or not a directory") from None


def write_bytes(root: Path, path: Path, data: bytes) -> None:
    """Write *path* under *root* as a new regular file: a link in its place is replaced, not written through."""
    make_parents(root, path)
    path = check_within(root, path)
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        info = None
    if info is not None and (_is_link(info) or not stat.S_ISREG(info.st_mode)):
        remove(root, path)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags, 0o666)
    except PermissionError:                 # Windows: a read-only file refuses the write; clear the bit and retry
        if os.name != "nt":
            raise
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        fd = os.open(path, flags, 0o666)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def _force_writable(func: Any, name: str, exc: Any) -> None:
    """`shutil.rmtree`'s error hook on Windows: clear the read-only bit and try the same step again.

    *exc* is an exception instance (Python 3.12's `onexc`) or a ``sys.exc_info()`` tuple (`onerror`). Anything
    that is not a permission problem is raised as it came, and so is a retry that fails again (a file another
    process has open): nothing is swallowed and nothing is left half removed in silence."""
    error = exc if isinstance(exc, BaseException) else exc[1]
    if not isinstance(error, PermissionError):
        raise error
    os.chmod(name, stat.S_IWRITE)
    result = func(name)
    close = getattr(result, "close", None)  # os.scandir hands back an iterator: close it, keeping no handle open
    if close is not None:
        close()


def _rmtree(path: Path) -> None:
    """`shutil.rmtree`, plus the read-only files Windows keeps (a git object under a snapshot repository is one).
    Everywhere else the call and what it raises are exactly `shutil.rmtree`'s."""
    if os.name != "nt":
        shutil.rmtree(path)
    elif sys.version_info >= (3, 12):       # `onerror` is deprecated from 3.12 on
        shutil.rmtree(path, onexc=_force_writable)
    else:
        shutil.rmtree(path, onerror=_force_writable)


def remove(root: Path, path: Path) -> None:
    """Remove *path* (a file, a link, or a whole directory tree) when check_within(root, path) allows it. A link is
    removed itself, never what it points to; inside a tree nothing is followed (shutil.rmtree's fd-based walk)."""
    path = check_within(root, path)
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return
    if stat.S_ISDIR(info.st_mode) and not _is_link(info):
        # POSIX: an fd-based walk that never follows a link. Windows: rmtree removes junctions and links without
        # descending into them (Python 3.8+), and makes a read-only file writable so that it can be removed.
        _rmtree(path)
    elif os.name != "nt":
        os.unlink(path)
    else:
        try:
            os.unlink(path)
        except PermissionError:             # a read-only file: clear that bit and try once more, as for a tree
            os.chmod(path, stat.S_IWRITE)
            os.unlink(path)
