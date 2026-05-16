import os
import sys
from pathlib import Path
from typing import Callable

PID_FILE = Path.home() / ".lynq" / "lynq.pid"
LOG_FILE = Path.home() / ".lynq" / "lynq.log"

# Messages
MSG_NOT_RUNNING = "lynq is not running"


def write_pid(pid: int) -> None:
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(pid), encoding="utf-8")


def read_pid() -> int | None:
    if not PID_FILE.exists():
        return None
    try:
        return int(PID_FILE.read_text(encoding="utf-8").strip())
    except (ValueError, OSError):
        return None


def remove_pid_file() -> None:
    try:
        PID_FILE.unlink()
    except FileNotFoundError:
        pass


def is_running(pid: int) -> bool:
    if sys.platform == "win32":
        return _is_running_windows(pid)
    return _is_running_unix(pid)


def _is_running_unix(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True


def _is_running_windows(pid: int) -> bool:
    import ctypes

    PROCESS_QUERY_INFORMATION = 0x0400
    handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_INFORMATION, False, pid)
    if not handle:
        return False
    ctypes.windll.kernel32.CloseHandle(handle)
    return True


def stop_daemon() -> bool:
    pid = read_pid()
    if pid is None or not is_running(pid):
        remove_pid_file()
        return False

    _terminate_process(pid)
    remove_pid_file()
    return True


def _terminate_process(pid: int) -> None:
    if sys.platform == "win32":
        import ctypes

        PROCESS_TERMINATE = 0x0001
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
        if handle:
            ctypes.windll.kernel32.TerminateProcess(handle, 0)
            ctypes.windll.kernel32.CloseHandle(handle)
    else:
        import signal

        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def daemonize(target_func: Callable[[], None]) -> None:
    if sys.platform == "win32":
        _daemonize_windows(target_func)
    else:
        _daemonize_unix(target_func)


def _daemonize_unix(target_func: Callable[[], None]) -> None:
    # First fork
    pid = os.fork()
    if pid > 0:
        os._exit(0)

    os.setsid()

    # Second fork
    pid = os.fork()
    if pid > 0:
        os._exit(0)

    # Grandchild: redirect stdio and run target
    _redirect_stdio()
    write_pid(os.getpid())
    target_func()


def _redirect_stdio() -> None:
    devnull_fd = os.open(os.devnull, os.O_RDWR)
    log_fd = os.open(str(LOG_FILE), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)

    os.dup2(devnull_fd, sys.stdin.fileno())
    os.dup2(log_fd, sys.stdout.fileno())
    os.dup2(log_fd, sys.stderr.fileno())

    os.close(devnull_fd)
    os.close(log_fd)


def _daemonize_windows(target_func: Callable[[], None]) -> None:
    import subprocess

    DETACHED_PROCESS = 0x00000008
    CREATE_NEW_PROCESS_GROUP = 0x00000200
    creation_flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP

    cmd = [sys.argv[0], "--daemon-worker"]
    proc = subprocess.Popen(
        cmd,
        creationflags=creation_flags,
        close_fds=True,
    )
    write_pid(proc.pid)
