import json
from pathlib import Path

REQUIRED_KEYS = {"checksum", "roots", "version"}


def read_bookmarks(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Bookmarks file not found: {path}")

    raw_text = path.read_text(encoding="utf-8")

    try:
        return json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Bookmarks file is not valid JSON: {path}") from exc


def format_bookmarks(raw: dict) -> dict:
    return {key: raw[key] for key in REQUIRED_KEYS if key in raw}
