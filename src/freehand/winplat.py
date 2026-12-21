"""Windows portability helpers for Freehand.

Every function here is a no-op or a direct equivalent on POSIX, so call sites can use them
unconditionally: ``detect_shell()``, ``build_argv()``, ``popen_shell()``, ``kill_tree()``,
``ensure_utf8_mode()``.
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from functools import lru_cache

IS_WIN = os.name == "nt"

_PROBE_MARKER = "freehand-shell-ok"
NO_BASH_HINT = (
    "bash was not found. Install Git for Windows (https://gitforwindows.org) and make sure "
    "bash.exe is on PATH, or set FREEHAND_SHELL to pwsh/powershell to use PowerShell instead."
)


@dataclass(frozen=True)
class Shell:
    kind: str          # "bash" | "pwsh" | "powershell"
    path: str

    @property
    def label(self) -> str:
        if self.kind == "bash":
            return "bash (Git Bash on Windows)"
        if self.kind == "pwsh":
            return "PowerShell 7 (pwsh)"
        return "Windows PowerShell"


def _norm(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _is_wsl_stub(path: str) -> bool:
    n = _norm(path)
    windir = os.environ.get("SystemRoot", r"C:\Windows")
    if n.startswith(_norm(os.path.join(windir, "System32")) + os.sep):
        return True
    return "\\windowsapps\\" in n


def _probe(argv: list[str]) -> bool:
    """Run a shell's version probe, writing to a temp file (pipes are not always available)."""
    fd, path = tempfile.mkstemp(prefix="freehand-probe-", suffix=".txt")
    try:
        with os.fdopen(fd, "wb") as f:
            kwargs: dict = {"stdout": f, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL, "timeout": 20}
            if IS_WIN:
                kwargs["creationflags"] = _CREATE_NO_WINDOW
            r = subprocess.run(argv, **kwargs)
        with open(path, "rb") as f:
            data = f.read()
        return r.returncode == 0 and _PROBE_MARKER.encode() in data
    except (OSError, subprocess.SubprocessError):
        return False
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _bash_candidates() -> list[str]:
    raw: list[str] = []
    env = os.environ.get("FREEHAND_SHELL", "").strip()
    if env and os.path.sep in env:
        raw.append(env)
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                 os.environ.get("LOCALAPPDATA")):
        if base:
            raw.append(os.path.join(base, "Git", "bin", "bash.exe"))
            raw.append(os.path.join(base, "Git", "usr", "bin", "bash.exe"))
            raw.append(os.path.join(base, "Programs", "Git", "bin", "bash.exe"))
    w = shutil.which("bash")
    if w:
        raw.append(w)
    seen, out = set(), []
    for p in raw:
        if not p or not os.path.isfile(p):
            continue
        n = _norm(p)
        if n in seen or _is_wsl_stub(p):
            continue
        seen.add(n)
        out.append(p)
    return out


def _find_bash() -> Shell | None:
    for p in _bash_candidates():
        if _probe([p, "-lc", f"printf {_PROBE_MARKER}"]) or _probe([p, "-c", f"printf {_PROBE_MARKER}"]):
            return Shell("bash", p)
    return None


def _find_pwsh() -> Shell | None:
    w = shutil.which("pwsh")
    if w and _probe([w, "-NoLogo", "-NoProfile", "-Command", f"Write-Output {_PROBE_MARKER}"]):
        return Shell("pwsh", w)
    return None


def _find_windows_powershell() -> Shell | None:
    w = shutil.which("powershell")
    if not w:
        windir = os.environ.get("SystemRoot", r"C:\Windows")
        cand = os.path.join(windir, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        w = cand if os.path.isfile(cand) else None
    if w and _probe([w, "-NoLogo", "-NoProfile", "-Command", f"Write-Output {_PROBE_MARKER}"]):
        return Shell("powershell", w)
    return None


@lru_cache(maxsize=1)
def detect_shell() -> Shell | None:
    """First working shell: Git Bash -> pwsh 7 -> Windows PowerShell 5.1 (Q5/Q6)."""
    if not IS_WIN:
        return Shell("bash", shutil.which("bash") or shutil.which("sh") or "bash")
    forced = os.environ.get("FREEHAND_SHELL", "").strip().lower()
    if forced in ("pwsh",):
        return _find_pwsh()
    if forced in ("powershell", "powershell5", "powershell.exe"):
        return _find_windows_powershell()
    if forced == "bash":
        return _find_bash()
    return _find_bash() or _find_pwsh() or _find_windows_powershell()


_CREATE_NEW_PROCESS_GROUP = 0x00000200
_CREATE_NO_WINDOW = 0x08000000
_PS_PRELUDE = (
    "chcp 65001 2>$null | Out-Null; "
    "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); "
    "$OutputEncoding = [Console]::OutputEncoding; "
)


def build_argv(shell: Shell, command: str) -> list[str]:
    """The argv that runs ``command`` in ``shell``, with the upstream ``bash -lc`` contract on POSIX."""
    if shell.kind == "bash":
        return [shell.path, "-lc", command]
    wrapped = _PS_PRELUDE + command + "\nif ($null -ne $LASTEXITCODE) { exit $LASTEXITCODE }"
    return [shell.path, "-NoLogo", "-NoProfile", "-Command", wrapped]


def popen_shell(shell: Shell, command: str, *, cwd: str, stdout=None, env: dict[str, str] | None = None,
                stdin=None) -> subprocess.Popen:
    """Start ``command`` in its own process group/session, with a Job Object on Windows."""
    if stdin is None:
        stdin = subprocess.DEVNULL
    kwargs: dict = {}
    if IS_WIN:
        kwargs["creationflags"] = _CREATE_NEW_PROCESS_GROUP | _CREATE_NO_WINDOW
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen(build_argv(shell, command), cwd=cwd, stdout=stdout, stderr=subprocess.STDOUT,
                            stdin=stdin, env=env, **kwargs)
    if IS_WIN:
        attach_job(proc)
    return proc


if IS_WIN:
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in
                    ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                     "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class _BASIC_LIMIT(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class _EXTENDED_LIMIT(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _BASIC_LIMIT),
            ("IoInfo", _IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    _CreateJobObjectW = _k32.CreateJobObjectW
    _CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _CreateJobObjectW.restype = wintypes.HANDLE
    _SetInformationJobObject = _k32.SetInformationJobObject
    _SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _SetInformationJobObject.restype = wintypes.BOOL
    _AssignProcessToJobObject = _k32.AssignProcessToJobObject
    _AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _AssignProcessToJobObject.restype = wintypes.BOOL
    _TerminateJobObject = _k32.TerminateJobObject
    _TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _TerminateJobObject.restype = wintypes.BOOL
    _CloseHandle = _k32.CloseHandle
    _CloseHandle.argtypes = [wintypes.HANDLE]
    _CloseHandle.restype = wintypes.BOOL

    class Job:
        """A Win32 Job Object that kills every process in it when the job is closed."""

        def __init__(self) -> None:
            handle = _CreateJobObjectW(None, None)
            if not handle:
                raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")
            info = _EXTENDED_LIMIT()
            info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if not _SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
                err = ctypes.get_last_error()
                _CloseHandle(handle)
                raise OSError(err, "SetInformationJobObject failed")
            self.handle = handle

        def assign(self, proc: subprocess.Popen) -> bool:
            handle = getattr(proc, "_handle", None)
            if handle is None:
                return False
            return bool(_AssignProcessToJobObject(self.handle, int(handle)))

        def terminate(self, code: int = 1) -> None:
            if self.handle:
                _TerminateJobObject(self.handle, code)

        def close(self) -> None:
            if self.handle:
                _CloseHandle(self.handle)
                self.handle = None

    def attach_job(proc: subprocess.Popen) -> Job | None:
        """Put ``proc`` in a fresh Job Object; returns None when the OS refuses (fallback is taskkill)."""
        try:
            job = Job()
        except OSError:
            return None
        if not job.assign(proc):
            job.close()
            return None
        proc._freehand_job = job  # type: ignore[attr-defined]
        return job

    def _taskkill(pid: int) -> None:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=15,
                           creationflags=_CREATE_NO_WINDOW, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError):
            pass


def kill_tree(proc: subprocess.Popen, code: int = 1) -> None:
    """Kill a process and everything it started; POSIX keeps the upstream ``os.killpg(SIGKILL)``."""
    if not IS_WIN:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        return
    job = getattr(proc, "_freehand_job", None)
    if job is not None:
        try:
            job.terminate(code)
        except OSError:
            pass
        finally:
            job.close()
            proc._freehand_job = None  # type: ignore[attr-defined]
        return
    _taskkill(proc.pid)


def _utf8_reexec_argv() -> list[str] | None:
    """argv that restarts this interpreter in UTF-8 mode, or None when the entry point cannot be replayed."""
    exe = sys.executable
    if not exe:
        return None
    if getattr(sys, "frozen", False):
        return [exe, *sys.argv[1:]]
    orig = list(getattr(sys, "orig_argv", []) or [])
    if orig and os.path.normcase(orig[0]) == os.path.normcase(exe):
        return [exe, "-X", "utf8", *orig[1:]]
    return None  # console-script shim: env still reaches children; in-process calls pass encoding explicitly


def _reconfigure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def ensure_utf8_mode() -> None:
    """Force UTF-8 on Windows: re-run this command under ``-X utf8`` / PYTHONUTF8 and propagate its status.

    ``os.execve`` is not usable here: the Windows emulation of exec crashes the process with an
    access violation often enough that starts would randomly die (observed on CPython 3.11.2).
    Running a child that inherits the same console and streams gives the same result reliably.
    """
    if not IS_WIN:
        return
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    if sys.flags.utf8_mode or os.environ.get("FREEHAND_UTF8_DONE") == "1":
        return
    if "pytest" in sys.modules:      # tests call main() in-process; leave the running interpreter alone
        return
    argv = _utf8_reexec_argv()
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "FREEHAND_UTF8_DONE": "1"}
    if argv is None:
        _reconfigure_stdio()
        return
    try:
        rc = subprocess.run(argv, env=env).returncode
    except KeyboardInterrupt:        # the console Ctrl-C reached both processes; stop replaying
        rc = 130
    raise SystemExit(rc)


def child_env(env: dict[str, str] | None = None) -> dict[str, str]:
    """Copy of ``env`` (or os.environ) with UTF-8 defaults for child Python processes."""
    out = dict(os.environ if env is None else env)
    if IS_WIN:
        out.setdefault("PYTHONUTF8", "1")
        out.setdefault("PYTHONIOENCODING", "utf-8")
    return out


def replace_retry(src, dst, attempts: int = 25, delay: float = 0.02) -> None:
    """os.replace, retried on Windows while another handle has the destination open.

    Windows refuses to replace a file whose other open handle lacked delete sharing (Python's ``open()`` does
    exactly that), where a POSIX rename over an open file succeeds. Readers hold files only briefly, so a short
    retry lets an atomic write through instead of failing a concurrent settings or transcript save.
    """
    if not IS_WIN:
        os.replace(src, dst)
        return
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay)
