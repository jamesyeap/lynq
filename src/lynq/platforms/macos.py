from pathlib import Path

CHROME_BASE = Path.home() / "Library" / "Application Support" / "Google" / "Chrome"
BOOKMARKS_FILENAME = "Bookmarks"


def get_chrome_profiles(base_path: Path = CHROME_BASE) -> list[tuple[str, Path]]:
    if not base_path.is_dir():
        return []

    profiles = []
    for entry in sorted(base_path.iterdir()):
        if not entry.is_dir():
            continue
        bookmarks_file = entry / BOOKMARKS_FILENAME
        if bookmarks_file.is_file():
            profiles.append((entry.name, bookmarks_file))

    return profiles
