import json
from pathlib import Path

import pytest
from git import Repo

from lynq.git_ops import (
    commit_profiles,
    init_or_open_repo,
    push_to_remote,
    set_remote,
    write_profile_file,
)


def _configure_git_user(repo: Repo) -> None:
    """Set a local git user so commits work in isolated test repos."""
    with repo.config_writer() as cfg:
        cfg.set_value("user", "name", "Test User")
        cfg.set_value("user", "email", "test@example.com")


class TestInitOrOpenRepo:
    def test_creates_new_repo_when_path_does_not_exist(self, tmp_path: Path):
        # Arrange
        new_path = tmp_path / "brand_new_repo"

        # Act
        repo = init_or_open_repo(new_path)

        # Assert
        assert new_path.exists()
        assert isinstance(repo, Repo)
        assert (new_path / ".git").is_dir()

    def test_opens_existing_repo_without_reinitialising(self, tmp_path: Path):
        # Arrange
        repo_path = tmp_path / "existing_repo"
        first_repo = init_or_open_repo(repo_path)
        first_git_dir = first_repo.git_dir

        # Act
        second_repo = init_or_open_repo(repo_path)

        # Assert — same .git directory, no second init
        assert second_repo.git_dir == first_git_dir


class TestWriteProfileFile:
    def test_creates_json_file_with_pretty_printed_content(self, tmp_path: Path):
        # Arrange
        bookmarks = {"checksum": "abc123", "version": 1, "roots": {}}

        # Act
        written_path = write_profile_file(tmp_path, "Default", bookmarks)

        # Assert
        assert written_path == tmp_path / "Default.json"
        assert written_path.exists()
        content = written_path.read_text(encoding="utf-8")
        parsed = json.loads(content)
        assert parsed == bookmarks
        # Pretty-printed: should contain newlines and indentation
        assert "\n" in content
        assert "  " in content

    def test_does_not_mutate_input_dict(self, tmp_path: Path):
        # Arrange
        bookmarks = {"checksum": "xyz", "roots": {"bookmark_bar": {}}}
        original_keys = set(bookmarks.keys())

        # Act
        write_profile_file(tmp_path, "Profile 1", bookmarks)

        # Assert
        assert set(bookmarks.keys()) == original_keys
        assert bookmarks["checksum"] == "xyz"


class TestCommitProfiles:
    def test_creates_commit_and_returns_sha_string(self, tmp_path: Path):
        # Arrange
        repo = init_or_open_repo(tmp_path / "repo")
        _configure_git_user(repo)
        write_profile_file(Path(repo.working_dir), "Default", {"roots": {}})

        # Act
        sha = commit_profiles(repo, ["Default"], "sync bookmarks")

        # Assert
        assert isinstance(sha, str)
        assert len(sha) == 40  # full SHA-1 hex
        assert repo.head.commit.hexsha == sha

    def test_returns_current_head_sha_without_new_commit_when_no_changes(
        self, tmp_path: Path
    ):
        # Arrange — make an initial commit first
        repo = init_or_open_repo(tmp_path / "repo")
        _configure_git_user(repo)
        write_profile_file(Path(repo.working_dir), "Default", {"roots": {}})
        sha_first = commit_profiles(repo, ["Default"], "initial commit")

        # Act — call again with identical content (no diff)
        sha_second = commit_profiles(repo, ["Default"], "should not commit")

        # Assert — SHA unchanged, no second commit created
        assert sha_second == sha_first
        assert repo.head.commit.hexsha == sha_first


class TestSetRemote:
    def test_creates_remote_when_none_exists(self, tmp_path: Path):
        # Arrange
        repo = init_or_open_repo(tmp_path / "repo")

        # Act
        set_remote(repo, "origin", "https://github.com/user/repo.git")

        # Assert
        assert "origin" in [r.name for r in repo.remotes]
        assert repo.remotes["origin"].url == "https://github.com/user/repo.git"

    def test_updates_url_when_remote_already_exists(self, tmp_path: Path):
        # Arrange
        repo = init_or_open_repo(tmp_path / "repo")
        repo.create_remote("origin", "https://github.com/user/old.git")

        # Act
        set_remote(repo, "origin", "https://github.com/user/new.git")

        # Assert
        assert repo.remotes["origin"].url == "https://github.com/user/new.git"


class TestPushToRemote:
    def test_raises_value_error_when_remote_does_not_exist(self, tmp_path: Path):
        # Arrange
        repo = init_or_open_repo(tmp_path / "repo")

        # Act / Assert
        with pytest.raises(ValueError, match="origin"):
            push_to_remote(repo, remote_name="origin")
