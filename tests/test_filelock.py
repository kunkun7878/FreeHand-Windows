"""The cross-platform ``flock`` shim Freehand uses for its session locks.

POSIX goes straight to :mod:`fcntl`; Windows re-implements the same subset on ``LockFileEx``. Both must behave the
same way where call sites depend on it: a held exclusive lock makes a second non-blocking attempt (shared or
exclusive) raise ``BlockingIOError``, ``LOCK_UN`` makes the file available again, and a raw file descriptor works
because ``control.py`` locks one.
"""
from __future__ import annotations

import errno
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from freehand import filelock

WINDOWS = os.name == "nt"
POSIX = os.name == "posix"
SRC = Path(__file__).resolve().parents[1] / "src"


def lock_file(tmp_path: Path, name: str = "session.lock"):
    path = tmp_path / name
    path.write_bytes(b"")
    return path


def child_env() -> dict[str, str]:
    """A child that imports the same source tree, whichever way freehand is installed."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(SRC), *(p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p)])
    return env


def test_the_four_flock_flags_are_distinct_nonzero_ints():
    ops = [filelock.LOCK_SH, filelock.LOCK_EX, filelock.LOCK_NB, filelock.LOCK_UN]
    assert len(set(ops)) == 4
    assert all(isinstance(op, int) and op > 0 for op in ops)


def test_exclusive_lock_turns_away_a_second_non_blocking_handle(tmp_path):
    path = lock_file(tmp_path)
    first, second = open(path, "r+b"), open(path, "r+b")
    try:
        filelock.flock(first, filelock.LOCK_EX | filelock.LOCK_NB)
        with pytest.raises(BlockingIOError) as caught:
            filelock.flock(second, filelock.LOCK_EX | filelock.LOCK_NB)
        assert caught.value.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, 33)
    finally:
        first.close()
        second.close()


def test_unlock_lets_the_next_holder_take_the_lock(tmp_path):
    path = lock_file(tmp_path)
    first, second = open(path, "r+b"), open(path, "r+b")
    try:
        filelock.flock(first, filelock.LOCK_EX | filelock.LOCK_NB)
        with pytest.raises(BlockingIOError):
            filelock.flock(second, filelock.LOCK_EX | filelock.LOCK_NB)
        filelock.flock(first, filelock.LOCK_UN)
        filelock.flock(second, filelock.LOCK_EX | filelock.LOCK_NB)
        filelock.flock(second, filelock.LOCK_UN)
    finally:
        first.close()
        second.close()


def test_a_shared_probe_conflicts_with_an_exclusive_lock(tmp_path):
    """How control.py looks at another process's session: a shared lock tried and let go at once."""
    path = lock_file(tmp_path)
    holder, probe = open(path, "r+b"), open(path, "r+b")
    try:
        filelock.flock(holder, filelock.LOCK_EX | filelock.LOCK_NB)
        with pytest.raises(BlockingIOError):
            filelock.flock(probe, filelock.LOCK_SH | filelock.LOCK_NB)
        filelock.flock(holder, filelock.LOCK_UN)
        filelock.flock(probe, filelock.LOCK_SH | filelock.LOCK_NB)   # nobody is running a turn now
        filelock.flock(probe, filelock.LOCK_UN)
    finally:
        holder.close()
        probe.close()


def test_shared_locks_coexist_and_keep_exclusive_locks_out(tmp_path):
    path = lock_file(tmp_path)
    first, second, third = (open(path, "r+b") for _ in range(3))
    try:
        filelock.flock(first, filelock.LOCK_SH | filelock.LOCK_NB)
        filelock.flock(second, filelock.LOCK_SH | filelock.LOCK_NB)
        with pytest.raises(BlockingIOError):
            filelock.flock(third, filelock.LOCK_EX | filelock.LOCK_NB)
        filelock.flock(first, filelock.LOCK_UN)
        filelock.flock(second, filelock.LOCK_UN)
        filelock.flock(third, filelock.LOCK_EX | filelock.LOCK_NB)
        filelock.flock(third, filelock.LOCK_UN)
    finally:
        for handle in (first, second, third):
            handle.close()


def test_a_raw_file_descriptor_can_be_locked_and_unlocked(tmp_path):
    """control.py opens the lock file with os.open() and hands the descriptor to flock()."""
    path = lock_file(tmp_path)
    fd = os.open(path, os.O_RDWR)
    holder = open(path, "r+b")
    try:
        filelock.flock(fd, filelock.LOCK_EX | filelock.LOCK_NB)
        with pytest.raises(BlockingIOError):
            filelock.flock(holder, filelock.LOCK_SH | filelock.LOCK_NB)
        filelock.flock(fd, filelock.LOCK_UN)
        filelock.flock(holder, filelock.LOCK_SH | filelock.LOCK_NB)
        filelock.flock(holder, filelock.LOCK_UN)
    finally:
        holder.close()
        os.close(fd)


def test_unlocking_something_that_is_not_locked_is_a_noop(tmp_path):
    """flock(LOCK_UN) on a handle that holds nothing succeeds on POSIX; the Windows shim must match."""
    path = lock_file(tmp_path)
    with open(path, "r+b") as handle:
        filelock.flock(handle, filelock.LOCK_UN)   # must not raise


def test_the_lock_is_exclusive_across_processes(tmp_path):
    path = lock_file(tmp_path)
    script = textwrap.dedent("""
        import sys
        from freehand import filelock
        handle = open(sys.argv[1], "r+b")
        filelock.flock(handle, filelock.LOCK_EX | filelock.LOCK_NB)
        print("locked", flush=True)
        sys.stdin.readline()              # hold the lock until the parent says so
        filelock.flock(handle, filelock.LOCK_UN)
        print("unlocked", flush=True)
    """)
    proc = subprocess.Popen([sys.executable, "-c", script, str(path)], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=child_env())
    try:
        assert proc.stdout.readline().strip() == "locked", proc.stderr.read()
        with open(path, "r+b") as handle:
            with pytest.raises(BlockingIOError):
                filelock.flock(handle, filelock.LOCK_EX | filelock.LOCK_NB)
            with pytest.raises(BlockingIOError):
                filelock.flock(handle, filelock.LOCK_SH | filelock.LOCK_NB)
        proc.stdin.write("go\n")
        proc.stdin.flush()
        assert proc.stdout.readline().strip() == "unlocked"
        assert proc.wait(timeout=60) == 0, proc.stderr.read()
        with open(path, "r+b") as handle:                 # free once the other process unlocked
            filelock.flock(handle, filelock.LOCK_EX | filelock.LOCK_NB)
            filelock.flock(handle, filelock.LOCK_UN)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=60)


def test_the_lock_goes_away_with_the_process_that_held_it(tmp_path):
    path = lock_file(tmp_path)
    script = textwrap.dedent("""
        import sys, time
        from freehand import filelock
        handle = open(sys.argv[1], "r+b")
        filelock.flock(handle, filelock.LOCK_EX | filelock.LOCK_NB)
        print("locked", flush=True)
        time.sleep(300)
    """)
    proc = subprocess.Popen([sys.executable, "-c", script, str(path)], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=child_env())
    try:
        assert proc.stdout.readline().strip() == "locked", proc.stderr.read()
        proc.kill()
        proc.wait(timeout=60)
        deadline = time.monotonic() + 10
        while True:                                        # the OS closes the handle; give it a moment
            try:
                with open(path, "r+b") as handle:
                    filelock.flock(handle, filelock.LOCK_EX | filelock.LOCK_NB)
                    filelock.flock(handle, filelock.LOCK_UN)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.1)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=60)

@pytest.mark.skipif(WINDOWS, reason="the fcntl compatibility layer is POSIX-only")
def test_posix_layer_keeps_fcntl_semantics_and_flags(tmp_path):
    import fcntl
    assert (filelock.LOCK_SH, filelock.LOCK_EX, filelock.LOCK_NB, filelock.LOCK_UN) == (
        fcntl.LOCK_SH, fcntl.LOCK_EX, fcntl.LOCK_NB, fcntl.LOCK_UN)
    path = lock_file(tmp_path)
    first, second = open(path, "r+b"), open(path, "r+b")
    try:
        filelock.flock(first, filelock.LOCK_EX | filelock.LOCK_NB)
        with pytest.raises(BlockingIOError):
            fcntl.flock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)     # the very lock fcntl itself reports
        filelock.flock(first, filelock.LOCK_UN)
    finally:
        first.close()
        second.close()


@pytest.mark.skipif(not WINDOWS, reason="LockFileEx is the Windows backend")
def test_windows_layer_has_no_fcntl_ioctl():
    # termios ioctls are POSIX-only; the Windows terminal code uses ConPTY instead, so the shim must not pretend.
    assert not hasattr(filelock, "ioctl")
