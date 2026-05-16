import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from lynq.cli import main


# ---------------------------------------------------------------------------
# lynq sync
# ---------------------------------------------------------------------------


class TestSyncCommand:
    def test_exits_1_with_clear_error_when_config_absent(self):
        # Arrange
        runner = CliRunner()

        with patch("lynq.cli.cfg.load_config", side_effect=FileNotFoundError("no config")):
            # Act
            result = runner.invoke(main, ["sync"])

        # Assert
        assert result.exit_code == 1
        assert "lynq init" in result.output or "Config not found" in result.output

    def test_calls_build_sync_callback_and_invokes_it_when_config_present(self):
        # Arrange
        runner = CliRunner()
        fake_config = {
            "github_token": "tok",
            "github_repo": "u/repo",
            "local_repo_path": "~/.lynq/repo",
            "profiles": ["Default"],
            "debounce_seconds": 3,
        }
        mock_callback = MagicMock()

        with (
            patch("lynq.cli.cfg.load_config", return_value=fake_config),
            patch("lynq.cli.watcher_mod.build_sync_callback", return_value=mock_callback) as mock_build,
        ):
            # Act
            result = runner.invoke(main, ["sync"])

        # Assert
        mock_build.assert_called_once_with(fake_config)
        mock_callback.assert_called_once()
        assert result.exit_code == 0


# ---------------------------------------------------------------------------
# lynq status
# ---------------------------------------------------------------------------


class TestStatusCommand:
    def test_shows_config_not_found_when_config_file_absent(self, tmp_path: Path):
        # Arrange
        runner = CliRunner()
        nonexistent = tmp_path / "config.json"

        with (
            patch("lynq.cli.cfg.config_path", return_value=nonexistent),
            patch("lynq.cli.daemon.read_pid", return_value=None),
        ):
            # Act
            result = runner.invoke(main, ["status"])

        # Assert
        assert result.exit_code == 0
        assert "Config not found" in result.output

    def test_shows_masked_token_and_running_when_daemon_is_active(self, tmp_path: Path):
        # Arrange
        runner = CliRunner()
        config_file = tmp_path / "config.json"
        config_file.write_text("{}", encoding="utf-8")

        fake_config = {
            "github_token": "ghp_abcdefgh",
            "github_repo": "user/bookmarks",
            "local_repo_path": "~/.lynq/repo",
            "profiles": ["Default"],
            "debounce_seconds": 3,
        }

        with (
            patch("lynq.cli.cfg.config_path", return_value=config_file),
            patch("lynq.cli.cfg.load_config", return_value=fake_config),
            patch("lynq.cli.daemon.read_pid", return_value=1234),
            patch("lynq.cli.daemon.is_running", return_value=True),
        ):
            # Act
            result = runner.invoke(main, ["status"])

        # Assert
        assert result.exit_code == 0
        assert "ghp_****" in result.output
        assert "running" in result.output
        assert "1234" in result.output

    def test_shows_stopped_when_daemon_is_not_running(self, tmp_path: Path):
        # Arrange
        runner = CliRunner()
        config_file = tmp_path / "config.json"
        config_file.write_text("{}", encoding="utf-8")

        fake_config = {
            "github_token": "tok_xyz",
            "github_repo": "user/bookmarks",
            "local_repo_path": "~/.lynq/repo",
            "profiles": [],
            "debounce_seconds": 3,
        }

        with (
            patch("lynq.cli.cfg.config_path", return_value=config_file),
            patch("lynq.cli.cfg.load_config", return_value=fake_config),
            patch("lynq.cli.daemon.read_pid", return_value=None),
            patch("lynq.cli.daemon.is_running", return_value=False),
        ):
            # Act
            result = runner.invoke(main, ["status"])

        # Assert
        assert result.exit_code == 0
        assert "stopped" in result.output


# ---------------------------------------------------------------------------
# lynq stop
# ---------------------------------------------------------------------------


class TestStopCommand:
    def test_prints_not_running_when_no_daemon_is_running(self):
        # Arrange
        runner = CliRunner()

        with patch("lynq.cli.daemon.stop_daemon", return_value=False):
            # Act
            result = runner.invoke(main, ["stop"])

        # Assert
        assert result.exit_code == 0
        assert "not running" in result.output

    def test_prints_stopped_when_daemon_was_running(self):
        # Arrange
        runner = CliRunner()

        with patch("lynq.cli.daemon.stop_daemon", return_value=True):
            # Act
            result = runner.invoke(main, ["stop"])

        # Assert
        assert result.exit_code == 0
        assert "stopped" in result.output


# ---------------------------------------------------------------------------
# lynq install-service / uninstall-service (non-macOS guard)
# ---------------------------------------------------------------------------


class TestServiceCommandsNonMacOS:
    def test_install_service_prints_macos_only_message_on_non_macos(self):
        # Arrange
        runner = CliRunner()

        with patch("lynq.cli.sys") as mock_sys:
            mock_sys.platform = "linux"
            mock_sys.exit = sys.exit

            # Act
            result = runner.invoke(main, ["install-service"])

        # Assert
        assert result.exit_code == 0
        assert "only supported on macOS" in result.output

    def test_uninstall_service_prints_macos_only_message_on_non_macos(self):
        # Arrange
        runner = CliRunner()

        with patch("lynq.cli.sys") as mock_sys:
            mock_sys.platform = "linux"
            mock_sys.exit = sys.exit

            # Act
            result = runner.invoke(main, ["uninstall-service"])

        # Assert
        assert result.exit_code == 0
        assert "only supported on macOS" in result.output
