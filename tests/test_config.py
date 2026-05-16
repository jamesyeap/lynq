import json
from pathlib import Path
from unittest.mock import patch

import pytest

from lynq.config import (
    CONFIG_FILENAME,
    REQUIRED_KEYS,
    config_path,
    default_config,
    load_config,
    save_config,
)


@pytest.fixture
def config_dir(tmp_path: Path):
    return tmp_path / ".lynq"


@pytest.fixture
def patched_config_path(config_dir: Path):
    config_file = config_dir / CONFIG_FILENAME
    with patch("lynq.config.CONFIG_DIR", config_dir):
        yield config_file


class TestConfigPath:
    def test_returns_path_inside_lynq_dir(self):
        # Arrange / Act
        path = config_path()

        # Assert
        assert path.name == CONFIG_FILENAME
        assert path.parent.name == ".lynq"


class TestDefaultConfig:
    def test_returns_all_required_keys(self):
        # Arrange / Act
        config = default_config()

        # Assert
        assert REQUIRED_KEYS.issubset(config.keys())

    def test_github_token_is_empty_string(self):
        assert default_config()["github_token"] == ""

    def test_profiles_is_empty_list(self):
        assert default_config()["profiles"] == []

    def test_debounce_seconds_is_three(self):
        assert default_config()["debounce_seconds"] == 3


class TestLoadConfig:
    def test_raises_file_not_found_when_absent(self, patched_config_path: Path):
        # Arrange — file does not exist (fixture only creates the dir reference)

        # Act / Assert
        with pytest.raises(FileNotFoundError, match="Config file not found"):
            load_config()

    def test_raises_value_error_when_missing_required_keys(
        self, patched_config_path: Path
    ):
        # Arrange
        patched_config_path.parent.mkdir(parents=True, exist_ok=True)
        patched_config_path.write_text(
            json.dumps({"github_token": "tok"}), encoding="utf-8"
        )

        # Act / Assert
        with pytest.raises(ValueError, match="missing required keys"):
            load_config()

    def test_loads_valid_config(self, patched_config_path: Path):
        # Arrange
        cfg = default_config()
        patched_config_path.parent.mkdir(parents=True, exist_ok=True)
        patched_config_path.write_text(json.dumps(cfg), encoding="utf-8")

        # Act
        loaded = load_config()

        # Assert
        assert loaded == cfg


class TestSaveConfig:
    def test_writes_valid_json(self, patched_config_path: Path):
        # Arrange
        cfg = default_config()

        # Act
        save_config(cfg)

        # Assert
        assert patched_config_path.exists()
        written = json.loads(patched_config_path.read_text(encoding="utf-8"))
        assert written == cfg

    def test_round_trips_with_load_config(self, patched_config_path: Path):
        # Arrange
        cfg = {**default_config(), "github_token": "ghp_test123", "profiles": ["Default"]}

        # Act
        save_config(cfg)
        loaded = load_config()

        # Assert
        assert loaded == cfg

    def test_is_atomic_writes_tmp_first(self, patched_config_path: Path, monkeypatch):
        # Arrange
        cfg = default_config()
        tmp_path_used = []

        original_write = Path.write_text

        def spy_write(self, data, **kwargs):
            tmp_path_used.append(self)
            return original_write(self, data, **kwargs)

        monkeypatch.setattr(Path, "write_text", spy_write)

        # Act
        save_config(cfg)

        # Assert — the .tmp file must have been written to before the final path
        assert any(str(p).endswith(".tmp") for p in tmp_path_used)

    def test_creates_parent_directories(self, tmp_path: Path):
        # Arrange
        deep_dir = tmp_path / "a" / "b" / ".lynq"
        deep_config = deep_dir / CONFIG_FILENAME
        cfg = default_config()

        with patch("lynq.config.CONFIG_DIR", deep_dir):
            # Act
            save_config(cfg)

        # Assert
        assert deep_config.exists()
