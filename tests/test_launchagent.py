"""Tests for the launchagent module.

All filesystem and subprocess interactions are mocked — nothing is written to
~/Library/LaunchAgents/ and launchctl is never invoked.
"""

from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest

from lynq import launchagent
from lynq.launchagent import (
    PLIST_LABEL,
    find_lynq_executable,
    install_service,
    plist_content,
    uninstall_service,
)


# ---------------------------------------------------------------------------
# plist_content
# ---------------------------------------------------------------------------


class TestPlistContent:
    def test_contains_plist_label(self):
        # Arrange
        executable = Path("/usr/local/bin/lynq")
        log_file = Path("/tmp/lynq.log")

        # Act
        content = plist_content(executable, log_file)

        # Assert
        assert PLIST_LABEL in content

    def test_contains_lynq_executable_path(self):
        # Arrange
        executable = Path("/usr/local/bin/lynq")
        log_file = Path("/tmp/lynq.log")

        # Act
        content = plist_content(executable, log_file)

        # Assert
        assert str(executable) in content

    def test_contains_daemon_worker_flag(self):
        # Arrange
        executable = Path("/usr/local/bin/lynq")
        log_file = Path("/tmp/lynq.log")

        # Act
        content = plist_content(executable, log_file)

        # Assert
        assert "--daemon-worker" in content

    def test_run_at_load_is_true(self):
        # Arrange
        executable = Path("/usr/local/bin/lynq")
        log_file = Path("/tmp/lynq.log")

        # Act
        content = plist_content(executable, log_file)

        # Assert
        # The RunAtLoad key should be immediately followed by <true/>
        assert "<key>RunAtLoad</key>" in content
        run_at_load_idx = content.index("<key>RunAtLoad</key>")
        snippet = content[run_at_load_idx : run_at_load_idx + 60]
        assert "<true/>" in snippet

    def test_keep_alive_is_true(self):
        # Arrange
        executable = Path("/usr/local/bin/lynq")
        log_file = Path("/tmp/lynq.log")

        # Act
        content = plist_content(executable, log_file)

        # Assert
        assert "<key>KeepAlive</key>" in content
        keep_alive_idx = content.index("<key>KeepAlive</key>")
        snippet = content[keep_alive_idx : keep_alive_idx + 50]
        assert "<true/>" in snippet


# ---------------------------------------------------------------------------
# find_lynq_executable
# ---------------------------------------------------------------------------


class TestFindLynqExecutable:
    def test_returns_path_when_found_on_path(self):
        # Arrange
        expected = "/usr/local/bin/lynq"

        with patch("shutil.which", return_value=expected):
            # Act
            result = find_lynq_executable()

        # Assert
        assert result == Path(expected)

    def test_raises_runtime_error_when_not_found_anywhere(self, tmp_path: Path):
        # Arrange — shutil.which returns None; fallback path does not exist
        fake_python = tmp_path / "python3"
        fake_python.touch()  # python exists but lynq sibling does not

        with (
            patch("shutil.which", return_value=None),
            patch("lynq.launchagent.sys") as mock_sys,
        ):
            mock_sys.executable = str(fake_python)

            # Act & Assert
            with pytest.raises(RuntimeError, match="lynq executable"):
                find_lynq_executable()


# ---------------------------------------------------------------------------
# install_service
# ---------------------------------------------------------------------------


class TestInstallService:
    def test_writes_plist_and_calls_launchctl_load(self, tmp_path: Path):
        # Arrange
        fake_plist_path = tmp_path / "com.lynq.watch.plist"
        fake_executable = Path("/usr/local/bin/lynq")
        fake_proc = MagicMock()
        fake_proc.returncode = 0

        with (
            patch("lynq.launchagent.PLIST_PATH", fake_plist_path),
            patch("lynq.launchagent.find_lynq_executable", return_value=fake_executable),
            patch("subprocess.run", return_value=fake_proc) as mock_run,
        ):
            # Act
            install_service()

        # Assert — plist file was written
        assert fake_plist_path.exists()
        content = fake_plist_path.read_text(encoding="utf-8")
        assert PLIST_LABEL in content

        # Assert — launchctl load was called with the plist path
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        assert args[0] == "launchctl"
        assert args[1] == "load"
        assert str(fake_plist_path) in args


# ---------------------------------------------------------------------------
# uninstall_service
# ---------------------------------------------------------------------------


class TestUninstallService:
    def test_calls_launchctl_unload_and_deletes_plist(self, tmp_path: Path):
        # Arrange
        fake_plist_path = tmp_path / "com.lynq.watch.plist"
        fake_plist_path.write_text("plist content", encoding="utf-8")
        fake_proc = MagicMock()
        fake_proc.returncode = 0

        with (
            patch("lynq.launchagent.PLIST_PATH", fake_plist_path),
            patch("subprocess.run", return_value=fake_proc) as mock_run,
        ):
            # Act
            uninstall_service()

        # Assert — launchctl unload was called
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        assert args[0] == "launchctl"
        assert args[1] == "unload"
        assert str(fake_plist_path) in args

        # Assert — plist file was removed
        assert not fake_plist_path.exists()

    def test_prints_not_installed_and_does_nothing_when_plist_absent(
        self, tmp_path: Path, capsys
    ):
        # Arrange
        fake_plist_path = tmp_path / "com.lynq.watch.plist"
        # File does NOT exist

        with (
            patch("lynq.launchagent.PLIST_PATH", fake_plist_path),
            patch("subprocess.run") as mock_run,
        ):
            # Act
            uninstall_service()

        # Assert
        captured = capsys.readouterr()
        assert "not installed" in captured.out.lower() or "Service not installed" in captured.out
        mock_run.assert_not_called()
