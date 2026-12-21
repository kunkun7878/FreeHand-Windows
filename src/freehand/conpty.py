"""A Windows pseudo console (ConPTY) for the integrated terminal: ctypes and the standard library only.

Windows has no pty(7). Since Windows 10 1809 (build 17763) kernel32 exports CreatePseudoConsole, which asks the
console host (conhost.exe) to give a child process a real console of our choosing while handing *us* that console's
screen as a stream of VT sequences - the same thing the POSIX side reads off a pty master. The web panel already
speaks xterm (web/terminal.js), so nothing above this module changes.

The public surface is what ``terminals.Terminal`` needs, and deliberately mirrors subprocess.Popen where it
overlaps: ``pid`` / ``poll()`` / ``wait()`` are what workbench.py and server.py already call on the POSIX Popen
(they ask ``t.process.poll() is None`` to know whether a shell is still running), and ``read()`` / ``write()`` /
``resize()`` / ``close()`` are the pty operations. On Windows ``Terminal.process`` *is* the ConPty, so callers do
not branch on the platform.

Known limits of the emulated console (Q9, "every terminal has to be perfect" - it is not, in two ways the OS, not
this code, decides):

* The pseudo console's code page starts as the system OEM code page (936 on a Chinese Windows, 437 on an English
  one), because a console's code page is a property of the console and the host cannot set the client's. Programs
  that write through WriteConsoleW (PowerShell, Python, node) are unaffected; a program that writes raw UTF-8 bytes
  to the console handle will be decoded as OEM until the user types ``chcp 65001`` in that shell.
* Old conhost, in the window Freehand's own TUI runs in, needs ENABLE_VIRTUAL_TERMINAL_PROCESSING before it
  understands VT at all. ``prepare_console()`` sets it (and the UTF-8 code page) on this process's console,
  best-effort: it is a no-op when there is no console attached (a GUI launch, a redirected stdout).
"""
from __future__ import annotations

import ctypes
import os
import queue
import subprocess
import threading
import time
from ctypes import wintypes

from freehand import winplat

IS_WIN = os.name == "nt"

CONPTY_HELP = (
    "The integrated terminal needs the Windows pseudo console (ConPTY), which arrived in Windows 10 version 1809 "
    "(build 17763); this Windows build does not export CreatePseudoConsole."
)


class ConPtyError(RuntimeError):
    """ConPTY is not available here, or the shell could not be started on a pseudo console."""


# ---- Win32 constants --------------------------------------------------------------------------------------------- #
_PROC_THREAD_ATTRIBUTE_PSEUDOCONSOLE = 0x00020016
_EXTENDED_STARTUPINFO_PRESENT = 0x00080000
_STARTF_USESTDHANDLES = 0x00000100
_CREATE_UNICODE_ENVIRONMENT = 0x00000400
_WAIT_OBJECT_0 = 0x00000000
_INFINITE = 0xFFFFFFFF
_ERROR_INVALID_HANDLE = 6
_ERROR_BROKEN_PIPE = 109
_ERROR_PIPE_NOT_CONNECTED = 233
_ERROR_NO_DATA = 232
_ERROR_OPERATION_ABORTED = 995
_ENABLE_PROCESSED_OUTPUT = 0x0001
_ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_FILE_SHARE_ALL = 0x00000007
_OPEN_EXISTING = 3
_DRAIN_GRACE = 0.25          # seconds to let conhost flush the last of the screen after the shell exits
_CP_UTF8 = 65001

if IS_WIN:
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class _COORD(ctypes.Structure):
    _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]


class _STARTUPINFOW(ctypes.Structure):
    """STARTUPINFOW, byte for byte (104 bytes on x64, 68 on x86 - ctypes aligns the pointers itself)."""

    _fields_ = [
        ("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR),
        ("lpTitle", wintypes.LPWSTR), ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD),
        ("dwXSize", wintypes.DWORD), ("dwYSize", wintypes.DWORD), ("dwXCountChars", wintypes.DWORD),
        ("dwYCountChars", wintypes.DWORD), ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
        ("wShowWindow", wintypes.WORD), ("cbReserved2", wintypes.WORD), ("lpReserved2", ctypes.c_void_p),
        ("hStdInput", wintypes.HANDLE), ("hStdOutput", wintypes.HANDLE), ("hStdError", wintypes.HANDLE),
    ]


class _STARTUPINFOEXW(ctypes.Structure):
    _fields_ = [("StartupInfo", _STARTUPINFOW), ("lpAttributeList", ctypes.c_void_p)]


class _PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE),
                ("dwProcessId", wintypes.DWORD), ("dwThreadId", wintypes.DWORD)]


class _Api:
    """The kernel32 entry points ConPTY needs, bound once. Missing symbols mean Windows without ConPTY."""

    def __init__(self) -> None:
        if not IS_WIN:
            raise ConPtyError("ConPTY is only available on Windows.")

        def bind(name, restype, *argtypes):
            function = getattr(_k32, name, None)
            if function is None:
                raise ConPtyError(CONPTY_HELP)
            function.restype = restype
            function.argtypes = list(argtypes)
            return function

        handle, dword, pointer = wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p
        self.CreatePipe = bind("CreatePipe", wintypes.BOOL, ctypes.POINTER(handle), ctypes.POINTER(handle),
                               ctypes.c_void_p, dword)
        self.CreatePseudoConsole = bind("CreatePseudoConsole", ctypes.c_long, _COORD, handle, handle, dword,
                                        ctypes.POINTER(ctypes.c_void_p))
        self.ResizePseudoConsole = bind("ResizePseudoConsole", ctypes.c_long, ctypes.c_void_p, _COORD)
        self.ClosePseudoConsole = bind("ClosePseudoConsole", None, ctypes.c_void_p)
        self.InitializeProcThreadAttributeList = bind("InitializeProcThreadAttributeList", wintypes.BOOL,
                                                      pointer, dword, dword, ctypes.POINTER(ctypes.c_size_t))
        self.UpdateProcThreadAttribute = bind("UpdateProcThreadAttribute", wintypes.BOOL, pointer, dword,
                                              ctypes.c_size_t, pointer, ctypes.c_size_t, pointer, pointer)
        self.DeleteProcThreadAttributeList = bind("DeleteProcThreadAttributeList", None, pointer)
        self.CreateProcessW = bind("CreateProcessW", wintypes.BOOL, wintypes.LPCWSTR, wintypes.LPWSTR, pointer,
                                   pointer, wintypes.BOOL, dword, pointer, wintypes.LPCWSTR,
                                   ctypes.POINTER(_STARTUPINFOW), ctypes.POINTER(_PROCESS_INFORMATION))
        self.CloseHandle = bind("CloseHandle", wintypes.BOOL, handle)
        self.ReadFile = bind("ReadFile", wintypes.BOOL, handle, pointer, dword, ctypes.POINTER(dword), pointer)
        self.WriteFile = bind("WriteFile", wintypes.BOOL, handle, pointer, dword, ctypes.POINTER(dword), pointer)
        self.CancelIoEx = bind("CancelIoEx", wintypes.BOOL, handle, pointer)
        self.TerminateProcess = bind("TerminateProcess", wintypes.BOOL, handle, wintypes.UINT)
        self.WaitForSingleObject = bind("WaitForSingleObject", dword, handle, dword)
        self.GetExitCodeProcess = bind("GetExitCodeProcess", wintypes.BOOL, handle, ctypes.POINTER(dword))
        self.CreateFileW = bind("CreateFileW", handle, wintypes.LPCWSTR, dword, dword, pointer, dword, dword,
                                handle)
        self.GetConsoleMode = bind("GetConsoleMode", wintypes.BOOL, handle, ctypes.POINTER(dword))
        self.SetConsoleMode = bind("SetConsoleMode", wintypes.BOOL, handle, dword)
        self.SetConsoleOutputCP = bind("SetConsoleOutputCP", wintypes.BOOL, wintypes.UINT)
        self.SetConsoleCP = bind("SetConsoleCP", wintypes.BOOL, wintypes.UINT)


_api_handle: "_Api | None" = None
_api_lock = threading.Lock()


def _api() -> _Api:
    global _api_handle
    with _api_lock:
        if _api_handle is None:
            _api_handle = _Api()
        return _api_handle


# ---- the console Freehand itself writes to (Q9/Q14) -------------------------------------------------------------- #
_console_ready = False


def prepare_console() -> bool:
    """Best-effort: make the console this process writes to understand VT and UTF-8; True when it changed.

    Windows Terminal and a current conhost already handle VT; an old conhost does only after
    ENABLE_VIRTUAL_TERMINAL_PROCESSING is set on its output handle. There is often no console at all (a GUI launch,
    stdout redirected to a pipe, a test runner), in which case this does nothing and says so by returning False.
    Flags are only ever added, never removed, so a terminal that is already set up is left exactly as it was.
    """
    global _console_ready
    if not IS_WIN:
        return False
    with _api_lock:
        if _console_ready:
            return False
        _console_ready = True
    try:
        api = _api()
    except ConPtyError:
        return False
    changed = False
    # CONOUT$ reaches the console even when stdout has been redirected; without one this fails and we stop here.
    handle = api.CreateFileW("CONOUT$", _GENERIC_READ | _GENERIC_WRITE, _FILE_SHARE_ALL, None, _OPEN_EXISTING, 0, None)
    if handle and handle != ctypes.c_void_p(-1).value:
        try:
            mode = wintypes.DWORD(0)
            if api.GetConsoleMode(handle, ctypes.byref(mode)):
                want = mode.value | _ENABLE_PROCESSED_OUTPUT | _ENABLE_VIRTUAL_TERMINAL_PROCESSING
                if want != mode.value and api.SetConsoleMode(handle, want):
                    changed = True
        finally:
            api.CloseHandle(handle)
    # chcp 65001 for this process's console (Q14). Python, PowerShell and node write through WriteConsoleW and do not
    # depend on the code page; this is for the programs that write raw UTF-8 bytes to a console handle.
    if api.SetConsoleOutputCP(_CP_UTF8):
        changed = True
    if api.SetConsoleCP(_CP_UTF8):
        changed = True
    return changed


# ---- the shell a pseudo console runs ----------------------------------------------------------------------------- #
def shell_argv(shell) -> list:
    """The interactive command line for *shell*, mirroring terminal_child.py's ``execv(shell, [shell, "-i"])``.

    An interactive shell, not ``-Command``/``-NoExit``: the terminal is the person's, so it starts the way the
    POSIX terminal starts bash, reading the profile the shell would normally read.
    """
    if shell.kind == "bash":
        return [shell.path, "-i"]
    return [shell.path, "-NoLogo", "-NoProfile"]


def shell_env(env=None):
    """The environment for the shell: the upstream TERM/COLORTERM, plus UTF-8 for whatever runs inside (Q14)."""
    out = winplat.child_env(env)
    out["TERM"] = "xterm-256color"
    out["COLORTERM"] = "truecolor"
    return out


def _env_block(env):
    r"""A CREATE_UNICODE_ENVIRONMENT block: "NAME=value\0" entries, sorted case-insensitively, ending in \0."""
    entries = sorted(env.items(), key=lambda kv: kv[0].upper())
    text = "".join(f"{name}={value}\0" for name, value in entries) + "\0"
    return ctypes.create_unicode_buffer(text, len(text))


# ---- the console itself ------------------------------------------------------------------------------------------ #
class _Input:
    """One queued write and the event its caller waits on."""

    __slots__ = ("data", "done", "error")

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.done = threading.Event()
        self.error = None


class _Child:
    """What winplat.Job/kill_tree need of a process: a pid and the handle to assign (a Popen lookalike)."""

    def __init__(self, handle: int, pid: int) -> None:
        self._handle = handle
        self.pid = pid
        self._freehand_job = None


class ConPty:
    """A shell running on a Windows pseudo console, its screen exposed as a byte stream."""

    def __init__(self, cwd: str, rows: int = 30, cols: int = 100, *, shell=None, env=None) -> None:
        self._api = _api()
        self._guard = threading.Lock()
        self._closing = threading.Event()
        self._exit_code = None
        self._queue = queue.Queue()
        self._reader = None
        self._in_write = 0
        self._out_read = 0
        self._hpc = 0
        self._hProcess = 0
        self._child = None
        self.pid = 0
        prepare_console()
        shell = shell or winplat.detect_shell()
        if shell is None:
            raise ValueError(winplat.NO_BASH_HINT)
        self.shell = shell
        self.argv = shell_argv(shell)
        self.cwd = str(cwd)
        self.rows, self.cols = rows, cols
        self._spawn(str(cwd), rows, cols, shell_env(env))
        self._writer = threading.Thread(target=self._drain_input, daemon=True, name="freehand-conpty-write")
        self._writer.start()
        self._reaper = threading.Thread(target=self._reap, daemon=True, name="freehand-conpty-reaper")
        self._reaper.start()

    # -- starting -------------------------------------------------------------------------------------------------- #
    def _spawn(self, cwd: str, rows: int, cols: int, env) -> None:
        api = self._api
        in_read, in_write = wintypes.HANDLE(), wintypes.HANDLE()
        out_read, out_write = wintypes.HANDLE(), wintypes.HANDLE()
        if not api.CreatePipe(ctypes.byref(in_read), ctypes.byref(in_write), None, 0):
            raise ConPtyError(f"CreatePipe failed: {ctypes.get_last_error()}")
        if not api.CreatePipe(ctypes.byref(out_read), ctypes.byref(out_write), None, 0):
            api.CloseHandle(in_read)
            api.CloseHandle(in_write)
            raise ConPtyError(f"CreatePipe failed: {ctypes.get_last_error()}")
        hpc = ctypes.c_void_p()
        hr = api.CreatePseudoConsole(_COORD(cols, rows), in_read, out_write, 0, ctypes.byref(hpc))
        if hr != 0:
            for handle in (in_read, in_write, out_read, out_write):
                api.CloseHandle(handle)
            raise ConPtyError(f"CreatePseudoConsole failed (0x{hr & 0xFFFFFFFF:08x})")
        self._hpc = hpc.value
        self._in_write, self._out_read = in_write.value, out_read.value
        # CreatePseudoConsole duplicated the two ends it needs; ours are done with.
        api.CloseHandle(in_read)
        api.CloseHandle(out_write)

        size = ctypes.c_size_t(0)
        api.InitializeProcThreadAttributeList(None, 1, 0, ctypes.byref(size))  # fails, and tells us the size
        attributes = ctypes.create_string_buffer(max(size.value, 8))
        list_pointer = ctypes.cast(attributes, ctypes.c_void_p)
        if not api.InitializeProcThreadAttributeList(list_pointer, 1, 0, ctypes.byref(size)):
            self._abort(ctypes.get_last_error(), "InitializeProcThreadAttributeList")
        process = _PROCESS_INFORMATION()
        try:
            # The attribute carries the HPCON itself, by value, sized like a pointer.
            if not api.UpdateProcThreadAttribute(list_pointer, 0, _PROC_THREAD_ATTRIBUTE_PSEUDOCONSOLE,
                                                 ctypes.c_void_p(self._hpc), ctypes.sizeof(ctypes.c_void_p),
                                                 None, None):
                self._abort(ctypes.get_last_error(), "UpdateProcThreadAttribute")
            startup = _STARTUPINFOEXW()
            startup.StartupInfo.cb = ctypes.sizeof(_STARTUPINFOEXW)
            startup.lpAttributeList = list_pointer
            # STARTF_USESTDHANDLES with null handles: without it Windows copies *this* process's standard handles
            # (our console, or a pipe) into the child, which then writes there and never touches the pseudo
            # console. Null handles tell the loader to take the console's own CONIN$/CONOUT$ instead.
            startup.StartupInfo.dwFlags = _STARTF_USESTDHANDLES
            command = ctypes.create_unicode_buffer(subprocess.list2cmdline(self.argv))
            block = _env_block(env)
            started = api.CreateProcessW(None, command, None, None, False,
                                         _EXTENDED_STARTUPINFO_PRESENT | _CREATE_UNICODE_ENVIRONMENT,
                                         ctypes.cast(block, ctypes.c_void_p), cwd,
                                         ctypes.byref(startup.StartupInfo), ctypes.byref(process))
            if not started:
                self._abort(ctypes.get_last_error(), f"CreateProcessW({self.argv[0]})")
        finally:
            api.DeleteProcThreadAttributeList(list_pointer)
        self._hProcess = int(process.hProcess)
        self.pid = int(process.dwProcessId)
        api.CloseHandle(process.hThread)
        self._child = _Child(self._hProcess, self.pid)
        try:
            job = winplat.Job()          # kills the whole tree when the Job is closed or terminated
            if job.assign(self._child):
                self._child._freehand_job = job
            else:
                job.close()
        except (OSError, AttributeError):
            pass                          # no Job: close() falls back to TerminateProcess / taskkill

    def _abort(self, code: int, what: str) -> None:
        """Undo a half-built pseudo console and raise, so a failure never leaves handles behind."""
        self._release_handles()
        raise ConPtyError(f"{what} failed with Windows error {code}")

    # -- the pty surface ------------------------------------------------------------------------------------------- #
    def read(self, size: int = 16384) -> bytes:
        """Block until the shell writes something. Returns b"" once the pseudo console has gone away."""
        if self._reader is None:
            self._reader = threading.current_thread()
        api, handle = self._api, self._out_read
        if not handle:
            return b""
        buffer = ctypes.create_string_buffer(size)
        read = wintypes.DWORD(0)
        if not api.ReadFile(handle, buffer, size, ctypes.byref(read), None):
            error = ctypes.get_last_error()
            if error in (_ERROR_BROKEN_PIPE, _ERROR_PIPE_NOT_CONNECTED, _ERROR_INVALID_HANDLE,
                         _ERROR_NO_DATA, _ERROR_OPERATION_ABORTED):
                return b""               # the console is gone: that is the end of the stream
            raise OSError(error, "ReadFile on the pseudo console failed")
        return buffer.raw[:read.value]

    def write(self, data: bytes, timeout: float = 2.0) -> None:
        """Queue *data* for the shell's input; TimeoutError when the shell does not take it within *timeout*.

        The real WriteFile runs on a thread of its own, because a pipe write blocks while the program inside the
        terminal is not reading - the POSIX side has the same 2 s deadline, through a non-blocking fd and select().
        """
        if not data:
            return
        if self._closing.is_set():
            raise OSError("The pseudo console has closed.")
        item = _Input(data)
        self._queue.put(item)
        if not item.done.wait(timeout):
            raise TimeoutError("the pseudo console did not accept the input in time")
        if item.error is not None:
            raise item.error

    def resize(self, rows: int, cols: int) -> None:
        """Resize the pseudo console; conhost tells the shell, the way SIGWINCH does on POSIX."""
        self.rows, self.cols = rows, cols
        if self._hpc:
            self._api.ResizePseudoConsole(self._hpc, _COORD(cols, rows))

    def close(self) -> None:
        """Terminate the shell tree, close the pseudo console and release every handle. Idempotent, thread-safe."""
        with self._guard:
            first = not self._closing.is_set()
            self._closing.set()
        if not first:
            return
        try:
            self._terminate()
            if self._hpc:
                self._api.ClosePseudoConsole(self._hpc)     # also closes conhost's end of our output pipe
                self._hpc = 0
            if self._out_read:
                self._api.CancelIoEx(self._out_read, None)  # a reader still inside ReadFile wakes up now
            reader = self._reader
            if reader is not None and reader is not threading.current_thread():
                reader.join(timeout=2)
            if self._hProcess:
                self._exit()                                # remember the code before the handle goes away
            self._release_handles()
        finally:
            self._queue.put(None)

    # -- subprocess.Popen's half ------------------------------------------------------------------------------------ #
    def poll(self):
        if self._exit_code is not None:
            return self._exit_code
        if not self._hProcess:
            return None
        if self._api.WaitForSingleObject(self._hProcess, 0) != _WAIT_OBJECT_0:
            return None
        return self._exit()

    def wait(self, timeout=None) -> int:
        if self._exit_code is not None:
            return self._exit_code
        millis = _INFINITE if timeout is None else max(0, int(timeout * 1000))
        if self._hProcess and self._api.WaitForSingleObject(self._hProcess, millis) == _WAIT_OBJECT_0:
            return self._exit()
        raise subprocess.TimeoutExpired("freehand-conpty", timeout)

    # -- inside ------------------------------------------------------------------------------------------------------ #
    def _exit(self) -> int:
        code = wintypes.DWORD(0)
        if self._api.GetExitCodeProcess(self._hProcess, ctypes.byref(code)):
            self._exit_code = int(code.value)
        else:
            self._exit_code = 0
        return self._exit_code

    def _reap(self) -> None:
        """Close the pseudo console once the shell has exited on its own.

        conhost keeps our output pipe open until ClosePseudoConsole, so without this the read thread would wait
        for bytes that are never coming; on POSIX the stream ends by itself when the pty's child goes away. The
        grace period lets the last of the screen drain first.
        """
        try:
            self.wait()
        except (OSError, subprocess.SubprocessError):
            return
        time.sleep(_DRAIN_GRACE)
        self.close()

    def _terminate(self) -> None:
        """The Windows stand-in for the POSIX close(): SIGHUP then SIGKILL, i.e. just make it go away."""
        child = self._child
        if child is None or self.poll() is not None:
            return
        try:
            winplat.kill_tree(child)        # Job Object → TerminateJobObject, taskkill /F /T fallback
        except (OSError, subprocess.SubprocessError):
            pass
        if self._hProcess and self.poll() is None:
            self._api.TerminateProcess(self._hProcess, 1)
        try:
            self.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass

    def _release_handles(self) -> None:
        api = self._api
        for name in ("_in_write", "_out_read", "_hProcess"):
            handle = getattr(self, name, 0)
            if handle:
                setattr(self, name, 0)
                api.CloseHandle(handle)
        if self._hpc:
            api.ClosePseudoConsole(self._hpc)
            self._hpc = 0

    def _drain_input(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            try:
                self._write_all(item.data)
            except OSError as error:
                item.error = error
            finally:
                item.done.set()

    def _write_all(self, data: bytes) -> None:
        api, handle, offset = self._api, self._in_write, 0
        if not handle:
            raise OSError(_ERROR_INVALID_HANDLE, "The pseudo console has closed.")
        while offset < len(data):
            chunk = data[offset:]
            buffer = ctypes.create_string_buffer(chunk, len(chunk))
            written = wintypes.DWORD(0)
            if not api.WriteFile(handle, buffer, len(chunk), ctypes.byref(written), None):
                raise OSError(ctypes.get_last_error(), "WriteFile on the pseudo console failed")
            if not written.value:
                raise OSError("The pseudo console accepted no input.")
            offset += written.value

    def __del__(self):  # pragma: no cover - a backstop for a Terminal that was dropped rather than closed
        try:
            self.close()
        except Exception:  # noqa: BLE001
            pass
