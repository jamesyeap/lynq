import time
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest
from watchdog.events import FileModifiedEvent, FileMovedEvent

from lynq.watcher import BookmarkEventHandler, BookmarkWatcher, build_sync_callback

DEBOUNCE = 0.05  # fast debounce for tests


# ---------------------------------------------------------------------------
# BookmarkEventHandler
# ---------------------------------------------------------------------------


class TestBookmarkEventHandlerModified:
    def test_fires_callback_after_debounce_on_matching_modified_event(
        self, tmp_path: Path
    ):
        # Arrange
        bookmarks = tmp_path / "Bookmarks"
        bookmarks.touch()
        callback = MagicMock()
        handler = BookmarkEventHandler([bookmarks], callback, DEBOUNCE)

        # Act
        handler.on_modified(FileModifiedEvent(str(bookmarks)))
        time.sleep(DEBOUNCE * 4)

        # Assert
        callback.assert_called_once()

    def test_fires_callback_on_moved_event_matching_dest_path(self, tmp_path: Path):
        # Arrange
        bookmarks = tmp_path / "Bookmarks"
        bak = tmp_path / "Bookmarks.bak"
        bookmarks.touch()
        bak.touch()
        callback = MagicMock()
        handler = BookmarkEventHandler([bookmarks], callback, DEBOUNCE)

        # Act — Chrome's atomic rename: .bak → Bookmarks
        handler.on_moved(FileMovedEvent(str(bak), str(bookmarks)))
        time.sleep(DEBOUNCE * 4)

        # Assert
        callback.assert_called_once()

    def test_does_not_fire_for_unrelated_path(self, tmp_path: Path):
        # Arrange
        bookmarks = tmp_path / "Bookmarks"
        unrelated = tmp_path / "other_file.txt"
        bookmarks.touch()
        callback = MagicMock()
        handler = BookmarkEventHandler([bookmarks], callback, DEBOUNCE)

        # Act
        handler.on_modified(FileModifiedEvent(str(unrelated)))
        time.sleep(DEBOUNCE * 4)

        # Assert
        callback.assert_not_called()

    def test_debounces_multiple_rapid_events_into_single_callback(
        self, tmp_path: Path
    ):
        # Arrange
        bookmarks = tmp_path / "Bookmarks"
        bookmarks.touch()
        callback = MagicMock()
        handler = BookmarkEventHandler([bookmarks], callback, DEBOUNCE)

        # Act — fire 10 events in rapid succession
        for _ in range(10):
            handler.on_modified(FileModifiedEvent(str(bookmarks)))
        time.sleep(DEBOUNCE * 4)

        # Assert — only one callback despite many events
        callback.assert_called_once()


# ---------------------------------------------------------------------------
# BookmarkWatcher lifecycle
# ---------------------------------------------------------------------------


class TestBookmarkWatcherLifecycle:
    def test_start_raises_runtime_error_when_called_twice(self, tmp_path: Path):
        # Arrange
        bookmarks = tmp_path / "Bookmarks"
        bookmarks.touch()
        watcher = BookmarkWatcher([bookmarks], MagicMock(), debounce_seconds=DEBOUNCE)

        # Act / Assert
        watcher.start()
        try:
            with pytest.raises(RuntimeError):
                watcher.start()
        finally:
            watcher.stop()

    def test_stop_is_safe_when_not_started(self, tmp_path: Path):
        # Arrange
        bookmarks = tmp_path / "Bookmarks"
        bookmarks.touch()
        watcher = BookmarkWatcher([bookmarks], MagicMock(), debounce_seconds=DEBOUNCE)

        # Act / Assert — must not raise
        watcher.stop()


# ---------------------------------------------------------------------------
# build_sync_callback
# ---------------------------------------------------------------------------

SAMPLE_BOOKMARKS_RAW = {"checksum": "abc", "roots": {}, "version": 1}
SAMPLE_BOOKMARKS_FORMATTED = {"checksum": "abc", "roots": {}, "version": 1}

BOOKMARKS_WITH_ONE_URL = {
    "checksum": "new",
    "version": 1,
    "roots": {
        "bookmark_bar": {
            "type": "folder",
            "children": [
                {"type": "url", "url": "https://newsite.com", "name": "New Site"},
            ],
        }
    },
}

OLD_BOOKMARKS_NO_URLS = {
    "checksum": "old",
    "version": 1,
    "roots": {"bookmark_bar": {"type": "folder", "children": []}},
}


class TestBuildSyncCallback:
    def _make_config(self, tmp_path: Path) -> dict:
        return {
            "local_repo_path": str(tmp_path / "repo"),
            "profiles": ["Default"],
            "debounce_seconds": 3,
        }

    def test_calls_each_step_in_order_with_correct_message_format(
        self, tmp_path: Path
    ):
        # Arrange
        config = self._make_config(tmp_path)
        fake_path = tmp_path / "Default" / "Bookmarks"
        fake_repo = MagicMock()
        fake_repo.working_dir = str(tmp_path / "repo")
        call_order: list[str] = []

        def record(name):
            def _inner(*args, **kwargs):
                call_order.append(name)
                if name == "get_chrome_profiles":
                    return [("Default", fake_path)]
                if name == "read_bookmarks":
                    return SAMPLE_BOOKMARKS_RAW
                if name == "format_bookmarks":
                    return SAMPLE_BOOKMARKS_FORMATTED
                if name == "init_or_open_repo":
                    return fake_repo
                if name == "write_profile_file":
                    return tmp_path / "repo" / "Default.json"
                if name == "commit_profiles":
                    return "abc123"
                return None
            return _inner

        with (
            patch("lynq.watcher.platforms.get_chrome_profiles", side_effect=record("get_chrome_profiles")),
            patch("lynq.watcher.chrome.read_bookmarks", side_effect=record("read_bookmarks")),
            patch("lynq.watcher.chrome.format_bookmarks", side_effect=record("format_bookmarks")),
            patch("lynq.watcher.git_ops.init_or_open_repo", side_effect=record("init_or_open_repo")),
            patch("lynq.watcher.git_ops.write_profile_file", side_effect=record("write_profile_file")),
            patch("lynq.watcher.git_ops.commit_profiles", side_effect=record("commit_profiles")) as mock_commit,
            patch("lynq.watcher.git_ops.push_to_remote", side_effect=record("push_to_remote")),
            patch("lynq.watcher.Path.exists", return_value=False),
        ):
            callback = build_sync_callback(config)

            # Act
            callback()

        # Assert — steps in correct order
        assert call_order == [
            "get_chrome_profiles",
            "init_or_open_repo",
            "read_bookmarks",
            "format_bookmarks",
            "write_profile_file",
            "commit_profiles",
            "push_to_remote",
        ]

        # Assert — commit message format (no "Added:" line when no prior file)
        commit_args = mock_commit.call_args
        message = commit_args[0][2]  # positional arg at index 2
        assert message.startswith("chore: sync bookmarks [Default] —")
        assert "Added:" not in message

    def test_commit_message_includes_added_line_when_new_bookmarks_present(
        self, tmp_path: Path
    ):
        # Arrange
        config = self._make_config(tmp_path)
        fake_path = tmp_path / "Default" / "Bookmarks"
        fake_repo = MagicMock()
        fake_repo.working_dir = str(tmp_path / "repo")

        import json as _json
        old_json = _json.dumps(OLD_BOOKMARKS_NO_URLS)

        with (
            patch("lynq.watcher.platforms.get_chrome_profiles", return_value=[("Default", fake_path)]),
            patch("lynq.watcher.chrome.read_bookmarks", return_value=SAMPLE_BOOKMARKS_RAW),
            patch("lynq.watcher.chrome.format_bookmarks", return_value=BOOKMARKS_WITH_ONE_URL),
            patch("lynq.watcher.git_ops.init_or_open_repo", return_value=fake_repo),
            patch("lynq.watcher.git_ops.write_profile_file", return_value=tmp_path / "repo" / "Default.json"),
            patch("lynq.watcher.git_ops.commit_profiles", return_value="abc123") as mock_commit,
            patch("lynq.watcher.git_ops.push_to_remote"),
            patch("lynq.watcher.Path.exists", return_value=True),
            patch("lynq.watcher.Path.read_text", return_value=old_json),
        ):
            callback = build_sync_callback(config)

            # Act
            callback()

        # Assert — "Added:" line present with the new bookmark name
        commit_args = mock_commit.call_args
        message = commit_args[0][2]
        assert "Added: New Site" in message

    def test_commit_message_includes_removed_line_when_bookmarks_deleted(
        self, tmp_path: Path
    ):
        # Arrange — old state has a URL that is absent from the new formatted bookmarks
        config = self._make_config(tmp_path)
        fake_path = tmp_path / "Default" / "Bookmarks"
        fake_repo = MagicMock()
        fake_repo.working_dir = str(tmp_path / "repo")

        import json as _json
        old_with_url = {
            "checksum": "old",
            "version": 1,
            "roots": {
                "bookmark_bar": {
                    "type": "folder",
                    "children": [
                        {"type": "url", "url": "https://oldsite.com", "name": "Old Site"},
                    ],
                }
            },
        }
        old_json = _json.dumps(old_with_url)
        new_empty_roots = {"checksum": "new", "version": 1, "roots": {"bookmark_bar": {"type": "folder", "children": []}}}

        with (
            patch("lynq.watcher.platforms.get_chrome_profiles", return_value=[("Default", fake_path)]),
            patch("lynq.watcher.chrome.read_bookmarks", return_value=SAMPLE_BOOKMARKS_RAW),
            patch("lynq.watcher.chrome.format_bookmarks", return_value=new_empty_roots),
            patch("lynq.watcher.git_ops.init_or_open_repo", return_value=fake_repo),
            patch("lynq.watcher.git_ops.write_profile_file", return_value=tmp_path / "repo" / "Default.json"),
            patch("lynq.watcher.git_ops.commit_profiles", return_value="abc123") as mock_commit,
            patch("lynq.watcher.git_ops.push_to_remote"),
            patch("lynq.watcher.Path.exists", return_value=True),
            patch("lynq.watcher.Path.read_text", return_value=old_json),
        ):
            callback = build_sync_callback(config)

            # Act
            callback()

        # Assert — "Removed:" line present with the deleted bookmark name
        commit_args = mock_commit.call_args
        message = commit_args[0][2]
        assert "Removed: Old Site" in message
        assert "Added:" not in message

    def test_commit_message_includes_both_added_and_removed_lines(
        self, tmp_path: Path
    ):
        # Arrange — old has one URL absent from new; new has a different URL absent from old
        config = self._make_config(tmp_path)
        fake_path = tmp_path / "Default" / "Bookmarks"
        fake_repo = MagicMock()
        fake_repo.working_dir = str(tmp_path / "repo")

        import json as _json
        old_with_gone = {
            "checksum": "old",
            "version": 1,
            "roots": {
                "bookmark_bar": {
                    "type": "folder",
                    "children": [
                        {"type": "url", "url": "https://gone.com", "name": "Gone Site"},
                    ],
                }
            },
        }
        old_json = _json.dumps(old_with_gone)
        new_with_fresh = {
            "checksum": "new",
            "version": 1,
            "roots": {
                "bookmark_bar": {
                    "type": "folder",
                    "children": [
                        {"type": "url", "url": "https://fresh.com", "name": "Fresh Site"},
                    ],
                }
            },
        }

        with (
            patch("lynq.watcher.platforms.get_chrome_profiles", return_value=[("Default", fake_path)]),
            patch("lynq.watcher.chrome.read_bookmarks", return_value=SAMPLE_BOOKMARKS_RAW),
            patch("lynq.watcher.chrome.format_bookmarks", return_value=new_with_fresh),
            patch("lynq.watcher.git_ops.init_or_open_repo", return_value=fake_repo),
            patch("lynq.watcher.git_ops.write_profile_file", return_value=tmp_path / "repo" / "Default.json"),
            patch("lynq.watcher.git_ops.commit_profiles", return_value="abc123") as mock_commit,
            patch("lynq.watcher.git_ops.push_to_remote"),
            patch("lynq.watcher.Path.exists", return_value=True),
            patch("lynq.watcher.Path.read_text", return_value=old_json),
        ):
            callback = build_sync_callback(config)

            # Act
            callback()

        # Assert — both "Added:" and "Removed:" lines present, Added before Removed
        commit_args = mock_commit.call_args
        message = commit_args[0][2]
        assert "Added: Fresh Site" in message
        assert "Removed: Gone Site" in message
        added_pos = message.index("Added:")
        removed_pos = message.index("Removed:")
        assert added_pos < removed_pos

    def test_exception_in_push_does_not_propagate(self, tmp_path: Path, capsys):
        # Arrange
        config = self._make_config(tmp_path)
        fake_path = tmp_path / "Default" / "Bookmarks"
        fake_repo = MagicMock()
        fake_repo.working_dir = str(tmp_path / "repo")

        with (
            patch("lynq.watcher.platforms.get_chrome_profiles", return_value=[("Default", fake_path)]),
            patch("lynq.watcher.chrome.read_bookmarks", return_value=SAMPLE_BOOKMARKS_RAW),
            patch("lynq.watcher.chrome.format_bookmarks", return_value=SAMPLE_BOOKMARKS_FORMATTED),
            patch("lynq.watcher.git_ops.init_or_open_repo", return_value=fake_repo),
            patch("lynq.watcher.git_ops.write_profile_file", return_value=tmp_path / "repo" / "Default.json"),
            patch("lynq.watcher.git_ops.commit_profiles", return_value="abc123"),
            patch("lynq.watcher.git_ops.push_to_remote", side_effect=ValueError("network error")),
            patch("lynq.watcher.Path.exists", return_value=False),
        ):
            callback = build_sync_callback(config)

            # Act — must not raise
            callback()

        # Assert — error written to stderr
        captured = capsys.readouterr()
        assert "network error" in captured.err
