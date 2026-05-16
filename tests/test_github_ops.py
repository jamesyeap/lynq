from unittest.mock import MagicMock, patch

import pytest
from github import GithubException

from lynq.github_ops import (
    ensure_repo_exists,
    get_clone_url,
    validate_token,
)

_MOCK_TOKEN = "ghp_testtoken123"
_MOCK_USERNAME = "octocat"
_MOCK_REPO_NAME = "octocat/bookmarks"
_MOCK_CLONE_URL = "https://github.com/octocat/bookmarks.git"


class TestValidateToken:
    def test_returns_username_on_success(self):
        # Arrange
        mock_user = MagicMock()
        mock_user.login = _MOCK_USERNAME

        with patch("lynq.github_ops.get_github_client") as mock_client_factory:
            mock_client = MagicMock()
            mock_client.get_user.return_value = mock_user
            mock_client_factory.return_value = mock_client

            # Act
            result = validate_token(_MOCK_TOKEN)

        # Assert
        assert result == _MOCK_USERNAME

    def test_raises_value_error_on_github_exception(self):
        # Arrange
        with patch("lynq.github_ops.get_github_client") as mock_client_factory:
            mock_client = MagicMock()
            mock_client.get_user.side_effect = GithubException(
                401, {"message": "Bad credentials"}, headers={}
            )
            mock_client_factory.return_value = mock_client

            # Act / Assert
            with pytest.raises(ValueError, match="Invalid GitHub token"):
                validate_token(_MOCK_TOKEN)


class TestEnsureRepoExists:
    def test_returns_clone_url_for_existing_repo(self):
        # Arrange
        mock_repo = MagicMock()
        mock_repo.clone_url = _MOCK_CLONE_URL

        with patch("lynq.github_ops.get_github_client") as mock_client_factory:
            mock_client = MagicMock()
            mock_client.get_repo.return_value = mock_repo
            mock_client_factory.return_value = mock_client

            # Act
            result = ensure_repo_exists(_MOCK_TOKEN, _MOCK_REPO_NAME)

        # Assert
        assert result == _MOCK_CLONE_URL
        mock_client.get_repo.assert_called_once_with(_MOCK_REPO_NAME)

    def test_creates_private_repo_and_returns_clone_url_when_not_found(self):
        # Arrange
        mock_new_repo = MagicMock()
        mock_new_repo.clone_url = _MOCK_CLONE_URL

        mock_user = MagicMock()
        mock_user.create_repo.return_value = mock_new_repo

        with patch("lynq.github_ops.get_github_client") as mock_client_factory:
            mock_client = MagicMock()
            mock_client.get_repo.side_effect = GithubException(
                404, {"message": "Not Found"}, headers={}
            )
            mock_client.get_user.return_value = mock_user
            mock_client_factory.return_value = mock_client

            # Act
            result = ensure_repo_exists(_MOCK_TOKEN, _MOCK_REPO_NAME)

        # Assert
        assert result == _MOCK_CLONE_URL
        mock_user.create_repo.assert_called_once_with(
            "bookmarks", private=True, auto_init=False
        )

    def test_raises_value_error_for_malformed_repo_name(self):
        # Arrange — repo_name without a slash

        # Act / Assert
        with pytest.raises(ValueError, match="owner/repo"):
            ensure_repo_exists(_MOCK_TOKEN, "bookmarks-no-slash")


class TestGetCloneUrl:
    def test_embeds_token_in_url_correctly(self):
        # Arrange
        token = "ghp_abc123"
        repo_name = "alice/my-bookmarks"

        # Act
        url = get_clone_url(token, repo_name)

        # Assert
        assert url == "https://ghp_abc123@github.com/alice/my-bookmarks.git"
        assert token in url
        assert "github.com" in url
        assert url.endswith(".git")
