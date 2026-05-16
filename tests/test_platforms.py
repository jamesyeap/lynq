from pathlib import Path
from unittest.mock import patch

import pytest

from lynq.platforms.macos import get_chrome_profiles as macos_get_profiles
from lynq.platforms.windows import get_chrome_profiles as windows_get_profiles


def _make_profile(base: Path, name: str, with_bookmarks: bool = True) -> Path:
    profile_dir = base / name
    profile_dir.mkdir(parents=True, exist_ok=True)
    if with_bookmarks:
        (profile_dir / "Bookmarks").write_text("{}", encoding="utf-8")
    return profile_dir


class TestMacOSPlatform:
    def test_returns_profiles_with_bookmarks(self, tmp_path: Path):
        # Arrange
        _make_profile(tmp_path, "Default")
        _make_profile(tmp_path, "Profile 1")

        # Act
        profiles = macos_get_profiles(base_path=tmp_path)

        # Assert
        names = [name for name, _ in profiles]
        assert "Default" in names
        assert "Profile 1" in names

    def test_excludes_dirs_without_bookmarks_file(self, tmp_path: Path):
        # Arrange
        _make_profile(tmp_path, "Default")
        _make_profile(tmp_path, "NoBookmarks", with_bookmarks=False)

        # Act
        profiles = macos_get_profiles(base_path=tmp_path)

        # Assert
        names = [name for name, _ in profiles]
        assert "Default" in names
        assert "NoBookmarks" not in names

    def test_returns_correct_bookmarks_paths(self, tmp_path: Path):
        # Arrange
        _make_profile(tmp_path, "Default")

        # Act
        profiles = macos_get_profiles(base_path=tmp_path)

        # Assert
        assert len(profiles) == 1
        name, path = profiles[0]
        assert name == "Default"
        assert path == tmp_path / "Default" / "Bookmarks"

    def test_returns_empty_list_when_base_does_not_exist(self, tmp_path: Path):
        # Arrange
        missing_base = tmp_path / "does_not_exist"

        # Act
        profiles = macos_get_profiles(base_path=missing_base)

        # Assert
        assert profiles == []

    def test_profile_names_match_directory_names(self, tmp_path: Path):
        # Arrange
        for profile_name in ["Default", "Profile 1", "Profile 2"]:
            _make_profile(tmp_path, profile_name)

        # Act
        profiles = macos_get_profiles(base_path=tmp_path)

        # Assert
        names = [name for name, _ in profiles]
        assert set(names) == {"Default", "Profile 1", "Profile 2"}

    def test_does_not_include_files_at_base_level(self, tmp_path: Path):
        # Arrange
        _make_profile(tmp_path, "Default")
        (tmp_path / "not_a_profile.txt").write_text("noise", encoding="utf-8")

        # Act
        profiles = macos_get_profiles(base_path=tmp_path)

        # Assert
        names = [name for name, _ in profiles]
        assert "not_a_profile.txt" not in names

    def test_never_touches_real_chrome_path(self, tmp_path: Path):
        """Passing a base_path always prevents access to real Chrome data."""
        # Arrange — tmp_path is empty, no real Chrome paths involved
        profiles = macos_get_profiles(base_path=tmp_path)

        # Assert
        assert profiles == []


class TestWindowsPlatform:
    def test_returns_profiles_with_bookmarks(self, tmp_path: Path):
        # Arrange
        _make_profile(tmp_path, "Default")
        _make_profile(tmp_path, "Profile 1")

        # Act
        profiles = windows_get_profiles(base_path=tmp_path)

        # Assert
        names = [name for name, _ in profiles]
        assert "Default" in names
        assert "Profile 1" in names

    def test_excludes_dirs_without_bookmarks_file(self, tmp_path: Path):
        # Arrange
        _make_profile(tmp_path, "Default")
        _make_profile(tmp_path, "NoBookmarks", with_bookmarks=False)

        # Act
        profiles = windows_get_profiles(base_path=tmp_path)

        # Assert
        names = [name for name, _ in profiles]
        assert "Default" in names
        assert "NoBookmarks" not in names

    def test_returns_correct_bookmarks_paths(self, tmp_path: Path):
        # Arrange
        _make_profile(tmp_path, "Default")

        # Act
        profiles = windows_get_profiles(base_path=tmp_path)

        # Assert
        assert len(profiles) == 1
        name, path = profiles[0]
        assert name == "Default"
        assert path == tmp_path / "Default" / "Bookmarks"

    def test_returns_empty_list_when_base_does_not_exist(self, tmp_path: Path):
        # Arrange
        missing_base = tmp_path / "does_not_exist"

        # Act
        profiles = windows_get_profiles(base_path=missing_base)

        # Assert
        assert profiles == []

    def test_profile_names_match_directory_names(self, tmp_path: Path):
        # Arrange
        for profile_name in ["Default", "Profile 1", "Profile 2"]:
            _make_profile(tmp_path, profile_name)

        # Act
        profiles = windows_get_profiles(base_path=tmp_path)

        # Assert
        names = [name for name, _ in profiles]
        assert set(names) == {"Default", "Profile 1", "Profile 2"}

    def test_uses_local_appdata_env_when_no_base_path(self, tmp_path: Path, monkeypatch):
        # Arrange — point LOCALAPPDATA to tmp_path so no real paths are touched
        chrome_user_data = tmp_path / "Google" / "Chrome" / "User Data"
        _make_profile(chrome_user_data, "Default")
        monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

        # Act
        profiles = windows_get_profiles()

        # Assert
        names = [name for name, _ in profiles]
        assert "Default" in names

    def test_never_touches_real_chrome_path(self, tmp_path: Path):
        """Passing a base_path always prevents access to real Chrome data."""
        profiles = windows_get_profiles(base_path=tmp_path)
        assert profiles == []
