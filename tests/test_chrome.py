import json
from pathlib import Path

import pytest

from lynq.chrome import format_bookmarks, read_bookmarks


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
