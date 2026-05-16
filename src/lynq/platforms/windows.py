import os
from pathlib import Path

BOOKMARKS_FILENAME = "Bookmarks"


def _default_base_path() -> Path:
    local_appdata = os.environ.get("LOCALAPPDATA", "")
    return Path(local_appdata) / "Google" / "Chrome" / "User Data"


def get_chrome_profiles(base_path: Path | None = None) -> list[tuple[str, Path]]:
    resolved_base = base_path if base_path is not None else _default_base_path()

    if not resolved_base.is_dir():
        return []

    profiles = []
    for entry in sorted(resolved_base.iterdir()):
        if not entry.is_dir():
            continue
        bookmarks_file = entry / BOOKMARKS_FILENAME
        if bookmarks_file.is_file():
            profiles.append((entry.name, bookmarks_file))

    return profiles
