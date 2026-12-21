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

__all__ = ["LOCK_SH", "LOCK_EX", "LOCK_NB", "LOCK_UN", "flock"]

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
