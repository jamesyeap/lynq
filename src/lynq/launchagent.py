"""macOS LaunchAgent management for lynq."""

import shutil
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PLIST_LABEL = "com.lynq.watch"
PLIST_PATH = Path.home() / "Library" / "LaunchAgents" / "com.lynq.watch.plist"

MSG_INSTALLED = "lynq LaunchAgent installed. It will start automatically at login."
MSG_UNINSTALLED = "lynq LaunchAgent uninstalled."
MSG_NOT_INSTALLED = "Service not installed."

_DAEMON_WORKER_FLAG = "--daemon-worker"


# ---------------------------------------------------------------------------
# plist generation
# ---------------------------------------------------------------------------


def plist_content(lynq_executable: Path, log_file: Path) -> str:
    """Return the LaunchAgent plist XML string."""
    executable_str = str(lynq_executable)
    log_str = str(log_file)

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{PLIST_LABEL}</string>
    <key>ProgramArguments</key>
    <array>
        <string>{executable_str}</string>
        <string>start</string>
        <string>{_DAEMON_WORKER_FLAG}</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>{log_str}</string>
    <key>StandardErrorPath</key>
    <string>{log_str}</string>
</dict>
</plist>
"""


# ---------------------------------------------------------------------------
# Executable discovery
# ---------------------------------------------------------------------------


def find_lynq_executable() -> Path:
    """Return the path to the lynq executable.

    Searches PATH first; falls back to the directory of the current Python
    interpreter. Raises RuntimeError if neither location yields an executable.
    """
    which_result = shutil.which("lynq")
    if which_result is not None:
        return Path(which_result)

    fallback = Path(sys.executable).parent / "lynq"
    if fallback.exists():
        return fallback

    raise RuntimeError(
        "Could not find the lynq executable. "
        "Ensure lynq is installed and available on your PATH."
    )


# ---------------------------------------------------------------------------
# Service management
# ---------------------------------------------------------------------------


def install_service() -> None:
    """Write the LaunchAgent plist and load it with launchctl."""
    executable = find_lynq_executable()
    log_file = Path.home() / "Library" / "Logs" / "lynq.log"

    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    PLIST_PATH.write_text(plist_content(executable, log_file), encoding="utf-8")

    result = subprocess.run(
        ["launchctl", "load", "-w", str(PLIST_PATH)],
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"launchctl load failed (exit {result.returncode}): "
            f"{result.stderr.decode().strip()}"
        )

    print(MSG_INSTALLED)


def uninstall_service() -> None:
    """Unload the LaunchAgent and remove the plist file."""
    if not PLIST_PATH.exists():
        print(MSG_NOT_INSTALLED)
        return

    subprocess.run(
        ["launchctl", "unload", "-w", str(PLIST_PATH)],
        capture_output=True,
    )

    PLIST_PATH.unlink()
    print(MSG_UNINSTALLED)
