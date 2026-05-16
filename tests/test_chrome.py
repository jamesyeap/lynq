import json
from pathlib import Path

import pytest

from lynq.chrome import diff_added, diff_removed, extract_urls, format_bookmarks, read_bookmarks


class TestReadBookmarks:
    def test_reads_fixture_correctly(self, sample_bookmarks_path: Path):
        # Arrange / Act
        result = read_bookmarks(sample_bookmarks_path)

        # Assert
        assert isinstance(result, dict)
        assert "checksum" in result
        assert "version" in result
        assert "roots" in result

    def test_raises_file_not_found_for_missing_file(self, tmp_path: Path):
        # Arrange
        missing = tmp_path / "Bookmarks"

        # Act / Assert
        with pytest.raises(FileNotFoundError, match="Bookmarks file not found"):
            read_bookmarks(missing)

    def test_raises_value_error_for_invalid_json(self, tmp_path: Path):
        # Arrange
        bad_file = tmp_path / "Bookmarks"
        bad_file.write_text("not json at all {{", encoding="utf-8")

        # Act / Assert
        with pytest.raises(ValueError, match="not valid JSON"):
            read_bookmarks(bad_file)

    def test_roots_contain_expected_sections(self, sample_bookmarks_path: Path):
        # Arrange / Act
        result = read_bookmarks(sample_bookmarks_path)

        # Assert
        roots = result["roots"]
        assert "bookmark_bar" in roots
        assert "other" in roots
        assert "synced" in roots


class TestFormatBookmarks:
    def test_retains_required_keys(self, sample_bookmarks_path: Path):
        # Arrange
        raw = read_bookmarks(sample_bookmarks_path)

        # Act
        formatted = format_bookmarks(raw)

        # Assert
        assert "checksum" in formatted
        assert "roots" in formatted
        assert "version" in formatted

    def test_strips_unknown_top_level_keys(self):
        # Arrange
        raw = {
            "checksum": "abc",
            "roots": {},
            "version": 1,
            "unknown_key": "should be removed",
            "another_extra": 42,
        }

        # Act
        formatted = format_bookmarks(raw)

        # Assert
        assert "unknown_key" not in formatted
        assert "another_extra" not in formatted
        assert set(formatted.keys()) == {"checksum", "roots", "version"}

    def test_does_not_mutate_input(self):
        # Arrange
        raw = {
            "checksum": "abc",
            "roots": {"bookmark_bar": {}},
            "version": 1,
            "extra_field": "do not remove from original",
        }
        original_keys = set(raw.keys())

        # Act
        format_bookmarks(raw)

        # Assert
        assert set(raw.keys()) == original_keys

    def test_handles_missing_required_keys_gracefully(self):
        # Arrange — only a subset of required keys present
        raw = {"checksum": "abc", "extra": "noise"}

        # Act
        formatted = format_bookmarks(raw)

        # Assert — only the keys that were present AND required are included
        assert set(formatted.keys()) == {"checksum"}


# ---------------------------------------------------------------------------
# TestExtractUrls
# ---------------------------------------------------------------------------

TREE_WITH_URLS = {
    "roots": {
        "bookmark_bar": {
            "type": "folder",
            "children": [
                {"type": "url", "url": "https://example.com", "name": "Example"},
                {
                    "type": "folder",
                    "children": [
                        {"type": "url", "url": "https://nested.com", "name": "Nested"},
                    ],
                },
            ],
        },
        "other": {
            "type": "folder",
            "children": [
                {"type": "url", "url": "https://other.com", "name": "Other"},
            ],
        },
    }
}


class TestExtractUrls:
    def test_returns_all_urls_including_nested(self):
        # Arrange / Act
        result = extract_urls(TREE_WITH_URLS)

        # Assert
        assert result == {"https://example.com", "https://nested.com", "https://other.com"}

    def test_returns_all_urls_from_fixture(self, sample_bookmarks_path: Path):
        # Arrange
        import json as _json
        raw = _json.loads(sample_bookmarks_path.read_text(encoding="utf-8"))

        # Act
        result = extract_urls(raw)

        # Assert — fixture has 5 url nodes
        assert "https://example.com" in result
        assert "https://another.example.com" in result
        assert "https://github.com" in result
        assert "https://readinglist.example.com" in result
        assert "https://synced.example.com" in result
        assert len(result) == 5

    def test_returns_empty_set_for_empty_roots(self):
        # Arrange
        tree = {"roots": {}}

        # Act
        result = extract_urls(tree)

        # Assert
        assert result == set()

    def test_ignores_folder_nodes(self):
        # Arrange
        tree = {
            "roots": {
                "bookmark_bar": {
                    "type": "folder",
                    "children": [
                        {"type": "folder", "name": "Empty Folder", "children": []},
                    ],
                }
            }
        }

        # Act
        result = extract_urls(tree)

        # Assert
        assert result == set()


# ---------------------------------------------------------------------------
# TestDiffAdded
# ---------------------------------------------------------------------------

OLD_FORMATTED = {
    "checksum": "old",
    "version": 1,
    "roots": {
        "bookmark_bar": {
            "type": "folder",
            "children": [
                {"type": "url", "url": "https://existing.com", "name": "Existing"},
            ],
        }
    },
}

NEW_FORMATTED_WITH_ADDITION = {
    "checksum": "new",
    "version": 1,
    "roots": {
        "bookmark_bar": {
            "type": "folder",
            "children": [
                {"type": "url", "url": "https://existing.com", "name": "Existing"},
                {"type": "url", "url": "https://newsite.com", "name": "New Site"},
            ],
        }
    },
}

NEW_FORMATTED_RENAMED = {
    "checksum": "new",
    "version": 1,
    "roots": {
        "bookmark_bar": {
            "type": "folder",
            "children": [
                {"type": "url", "url": "https://existing.com", "name": "Renamed"},
            ],
        }
    },
}


class TestDiffAdded:
    def test_returns_names_of_added_urls(self):
        # Arrange / Act
        result = diff_added(OLD_FORMATTED, NEW_FORMATTED_WITH_ADDITION)

        # Assert
        assert result == ["New Site"]

    def test_returns_empty_list_when_old_is_none(self):
        # Arrange / Act
        result = diff_added(None, NEW_FORMATTED_WITH_ADDITION)

        # Assert
        assert result == []

    def test_returns_empty_list_when_old_is_empty_dict(self):
        # Arrange / Act
        result = diff_added({}, NEW_FORMATTED_WITH_ADDITION)

        # Assert
        assert result == []

    def test_does_not_return_renamed_url(self):
        # Arrange — same URL, different name
        # Act
        result = diff_added(OLD_FORMATTED, NEW_FORMATTED_RENAMED)

        # Assert — URL existed in old, so not "added"
        assert result == []

    def test_returns_sorted_list(self):
        # Arrange
        new = {
            "checksum": "new",
            "version": 1,
            "roots": {
                "bookmark_bar": {
                    "type": "folder",
                    "children": [
                        {"type": "url", "url": "https://z.com", "name": "Zebra"},
                        {"type": "url", "url": "https://a.com", "name": "Apple"},
                    ],
                }
            },
        }

        # Act
        result = diff_added({}, new)

        # Assert — empty old → []
        assert result == []

        result2 = diff_added(OLD_FORMATTED, new)
        assert result2 == ["Apple", "Zebra"]

    def test_does_not_mutate_old_input(self):
        # Arrange
        import copy
        old_copy = copy.deepcopy(OLD_FORMATTED)

        # Act
        diff_added(OLD_FORMATTED, NEW_FORMATTED_WITH_ADDITION)

        # Assert
        assert OLD_FORMATTED == old_copy

    def test_does_not_mutate_new_input(self):
        # Arrange
        import copy
        new_copy = copy.deepcopy(NEW_FORMATTED_WITH_ADDITION)

        # Act
        diff_added(OLD_FORMATTED, NEW_FORMATTED_WITH_ADDITION)

        # Assert
        assert NEW_FORMATTED_WITH_ADDITION == new_copy


# ---------------------------------------------------------------------------
# TestDiffRemoved
# ---------------------------------------------------------------------------

NEW_FORMATTED_WITHOUT_EXISTING = {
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


class TestDiffRemoved:
    def test_returns_names_of_removed_urls(self):
        # Arrange — old has "Existing", new does not
        # Act
        result = diff_removed(OLD_FORMATTED, NEW_FORMATTED_WITHOUT_EXISTING)

        # Assert
        assert result == ["Existing"]

    def test_returns_empty_list_when_old_is_none(self):
        # Arrange / Act
        result = diff_removed(None, NEW_FORMATTED_WITH_ADDITION)

        # Assert
        assert result == []

    def test_returns_empty_list_when_old_is_empty_dict(self):
        # Arrange / Act
        result = diff_removed({}, NEW_FORMATTED_WITH_ADDITION)

        # Assert
        assert result == []

    def test_does_not_return_name_when_url_exists_in_both(self):
        # Arrange — same URL present in old and new (even with different name)
        # Act
        result = diff_removed(OLD_FORMATTED, NEW_FORMATTED_RENAMED)

        # Assert — URL still present, so not removed
        assert result == []

    def test_returns_empty_list_when_nothing_was_removed(self):
        # Arrange — new is a superset of old
        # Act
        result = diff_removed(OLD_FORMATTED, NEW_FORMATTED_WITH_ADDITION)

        # Assert
        assert result == []

    def test_returns_sorted_list(self):
        # Arrange — old has two URLs, new has neither
        old = {
            "checksum": "old",
            "version": 1,
            "roots": {
                "bookmark_bar": {
                    "type": "folder",
                    "children": [
                        {"type": "url", "url": "https://z.com", "name": "Zebra"},
                        {"type": "url", "url": "https://a.com", "name": "Apple"},
                    ],
                }
            },
        }
        new = {"checksum": "new", "version": 1, "roots": {"bookmark_bar": {"type": "folder", "children": []}}}

        # Act
        result = diff_removed(old, new)

        # Assert
        assert result == ["Apple", "Zebra"]

    def test_does_not_mutate_old_input(self):
        # Arrange
        import copy
        old_copy = copy.deepcopy(OLD_FORMATTED)

        # Act
        diff_removed(OLD_FORMATTED, NEW_FORMATTED_WITHOUT_EXISTING)

        # Assert
        assert OLD_FORMATTED == old_copy

    def test_does_not_mutate_new_input(self):
        # Arrange
        import copy
        new_copy = copy.deepcopy(NEW_FORMATTED_WITHOUT_EXISTING)

        # Act
        diff_removed(OLD_FORMATTED, NEW_FORMATTED_WITHOUT_EXISTING)

        # Assert
        assert NEW_FORMATTED_WITHOUT_EXISTING == new_copy
