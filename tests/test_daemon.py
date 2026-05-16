from pathlib import Path
from unittest.mock import patch

import pytest

import lynq.daemon as daemon_mod


# ---------------------------------------------------------------------------
# write_pid
# ---------------------------------------------------------------------------


class TestWritePid:
    def test_writes_pid_to_expected_path(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        # Arrange
        pid_file = tmp_path / "lynq.pid"
        monkeypatch.setattr(daemon_mod, "PID_FILE", pid_file)

        # Act
        daemon_mod.write_pid(12345)

        # Assert
        assert pid_file.read_text(encoding="utf-8") == "12345"

    def test_creates_parent_directory_if_missing(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        # Arrange
        pid_file = tmp_path / "subdir" / "lynq.pid"
        monkeypatch.setattr(daemon_mod, "PID_FILE", pid_file)

        # Act
        daemon_mod.write_pid(99)

        # Assert
        assert pid_file.exists()
        assert pid_file.read_text(encoding="utf-8") == "99"


# ---------------------------------------------------------------------------
# read_pid
# ---------------------------------------------------------------------------


class TestReadPid:
    def test_returns_none_when_file_absent(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        # Arrange
        pid_file = tmp_path / "nonexistent.pid"
        monkeypatch.setattr(daemon_mod, "PID_FILE", pid_file)

        # Act
        result = daemon_mod.read_pid()

        # Assert
        assert result is None

    def test_returns_integer_pid_when_file_exists(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        # Arrange
        pid_file = tmp_path / "lynq.pid"
        pid_file.write_text("42", encoding="utf-8")
        monkeypatch.setattr(daemon_mod, "PID_FILE", pid_file)

        # Act
        result = daemon_mod.read_pid()

        # Assert
        assert result == 42

    def test_returns_none_for_malformed_pid_file(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        # Arrange
        pid_file = tmp_path / "lynq.pid"
        pid_file.write_text("not-an-integer", encoding="utf-8")
        monkeypatch.setattr(daemon_mod, "PID_FILE", pid_file)

        # Act
        result = daemon_mod.read_pid()

        # Assert
        assert result is None


# ---------------------------------------------------------------------------
# remove_pid_file
# ---------------------------------------------------------------------------


class TestRemovePidFile:
    def test_no_op_when_file_does_not_exist(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        # Arrange
        pid_file = tmp_path / "nonexistent.pid"
        monkeypatch.setattr(daemon_mod, "PID_FILE", pid_file)

        # Act / Assert — must not raise
        daemon_mod.remove_pid_file()

    def test_deletes_file_when_it_exists(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        # Arrange
        pid_file = tmp_path / "lynq.pid"
        pid_file.write_text("1", encoding="utf-8")
        monkeypatch.setattr(daemon_mod, "PID_FILE", pid_file)

        # Act
        daemon_mod.remove_pid_file()

        # Assert
        assert not pid_file.exists()


# ---------------------------------------------------------------------------
# is_running
# ---------------------------------------------------------------------------


class TestIsRunning:
    def test_returns_false_for_almost_certainly_nonexistent_pid(self):
        # Arrange
        impossible_pid = 999_999_999

        # Act
        result = daemon_mod.is_running(impossible_pid)

        # Assert
        assert result is False
