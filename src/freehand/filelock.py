"""Cross-platform advisory file locking.

POSIX delegates to :func:`fcntl.flock`.  Windows has no flock; this module re-implements the
subset Freehand uses (LOCK_SH / LOCK_EX / LOCK_NB / LOCK_UN and :func:`flock`) on top of Win32
``LockFileEx`` through :mod:`ctypes`, so call sites keep their existing idioms::

    from freehand import filelock as fcntl
    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)

Only ``flock`` is provided.  ``fcntl.ioctl`` (used for terminal window sizes) is deliberately
absent; the Windows terminal code uses ConPTY instead.
"""
from __future__ import annotations

import os

__all__ = ["LOCK_SH", "LOCK_EX", "LOCK_NB", "LOCK_UN", "flock", "open_shared"]

if os.name == "posix":
    import fcntl as _fcntl

    LOCK_SH = _fcntl.LOCK_SH
    LOCK_EX = _fcntl.LOCK_EX
    LOCK_NB = _fcntl.LOCK_NB
    LOCK_UN = _fcntl.LOCK_UN

    def flock(f, op: int) -> None:
        _fcntl.flock(f, op)

else:  # nt (and anything else without fcntl)
    import ctypes
    import msvcrt
    from ctypes import wintypes

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _LOCKFILE_FAIL_IMMEDIATELY = 0x00000001
    _LOCKFILE_EXCLUSIVE_LOCK = 0x00000002
    _ERROR_LOCK_VIOLATION = 33
    _ERROR_NOT_LOCKED = 158

    # Values are private to this module; they mirror fcntl's on POSIX so call sites read the same.
    LOCK_SH = 0x01
    LOCK_EX = 0x02
    LOCK_NB = 0x04
    LOCK_UN = 0x08

    class _OVERLAPPED(ctypes.Structure):
        _fields_ = [
            ("Internal", ctypes.c_void_p),
            ("InternalHigh", ctypes.c_void_p),
            ("Offset", wintypes.DWORD),
            ("OffsetHigh", wintypes.DWORD),
            ("hEvent", wintypes.HANDLE),
        ]

    _LockFileEx = _kernel32.LockFileEx
    _LockFileEx.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(_OVERLAPPED),
    ]
    _LockFileEx.restype = wintypes.BOOL

    _UnlockFileEx = _kernel32.UnlockFileEx
    _UnlockFileEx.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(_OVERLAPPED),
    ]
    _UnlockFileEx.restype = wintypes.BOOL

    def _handle_of(f) -> int:
        fd = f if isinstance(f, int) else f.fileno()
        return msvcrt.get_osfhandle(fd)

    def _raise_last(error: int) -> None:
        if error == _ERROR_LOCK_VIOLATION:
            raise BlockingIOError(error, ctypes.FormatError(error))
        raise OSError(error, ctypes.FormatError(error))

    def flock(f, op: int) -> None:
        handle = wintypes.HANDLE(_handle_of(f))
        ov = _OVERLAPPED()
        if op & LOCK_UN:
            ok = _UnlockFileEx(handle, 0, 1, 0, ctypes.byref(ov))
            if not ok:
                err = ctypes.get_last_error()
                if err == _ERROR_NOT_LOCKED:  # flock() on an unlocked handle is a no-op on POSIX
                    return
                _raise_last(err)
            return
        flags = 0
        if op & LOCK_EX:
            flags |= _LOCKFILE_EXCLUSIVE_LOCK
        if op & LOCK_NB:
            flags |= _LOCKFILE_FAIL_IMMEDIATELY
        ok = _LockFileEx(handle, flags, 0, 1, 0, ctypes.byref(ov))
        if not ok:
            _raise_last(ctypes.get_last_error())


if os.name == "posix":
    def open_shared(path):
        """Open ``path`` read/write (creating it) with the plain POSIX flags Freehand used for lock files."""
        return os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
else:
    _CreateFileW = _kernel32.CreateFileW
    _CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                             wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _CreateFileW.restype = wintypes.HANDLE
    _INVALID_HANDLE = wintypes.HANDLE(-1).value
    _GENERIC_READ_WRITE = 0x80000000 | 0x40000000
    _FILE_SHARE_ALL = 0x1 | 0x2 | 0x4          # read, write and *delete*
    _OPEN_ALWAYS = 4
    _FILE_ATTRIBUTE_NORMAL = 0x80

    def open_shared(path):
        """Open ``path`` read/write (creating it) with delete sharing: a session folder can still be removed while
        its lock is held (Windows refuses to delete a file whose open handle withheld delete sharing). Renaming the
        parent directory is still refused by Windows; callers that move such a directory handle that case."""
        handle = _CreateFileW(os.fspath(path), _GENERIC_READ_WRITE, _FILE_SHARE_ALL, None, _OPEN_ALWAYS,
                              _FILE_ATTRIBUTE_NORMAL, None)
        if handle is None or handle == _INVALID_HANDLE:
            raise ctypes.WinError(ctypes.get_last_error())
        return msvcrt.open_osfhandle(handle, os.O_RDWR)
