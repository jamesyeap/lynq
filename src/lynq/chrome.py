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


def _collect(node: dict, result: dict[str, str]) -> None:
    """Recursively accumulate {url: name} from a bookmark node and its children."""
    if node.get("type") == "url":
        url = node.get("url")
        name = node.get("name", "")
        if url:
            result[url] = name
    for child in node.get("children", []):
        _collect(child, result)


def extract_urls(tree: dict) -> set[str]:
    """Return the set of all URL values from a formatted bookmark tree."""
    result: dict[str, str] = {}
    for root_node in tree.get("roots", {}).values():
        _collect(root_node, result)
    return set(result.keys())


def diff_added(old_formatted: dict | None, new_formatted: dict) -> list[str]:
    """Return sorted list of bookmark names added in new_formatted vs old_formatted.

    Matched by URL — a URL present in both is not considered added even if the
    name changed. Returns [] when old_formatted is empty or None (first sync).
    """
    if not old_formatted:
        return []

    old_map: dict[str, str] = {}
    for root_node in old_formatted.get("roots", {}).values():
        _collect(root_node, old_map)

    new_map: dict[str, str] = {}
    for root_node in new_formatted.get("roots", {}).values():
        _collect(root_node, new_map)

    added_names = [
        name for url, name in new_map.items() if url not in old_map
    ]
    return sorted(added_names)


def diff_removed(old_formatted: dict | None, new_formatted: dict) -> list[str]:
    """Return sorted list of bookmark names removed in new_formatted vs old_formatted.

    Matched by URL — a URL present in both is not considered removed even if the
    name changed. Returns [] when old_formatted is None or empty (no prior state).
    Does not mutate either input.
    """
    if not old_formatted:
        return []

    old_map: dict[str, str] = {}
    for root_node in old_formatted.get("roots", {}).values():
        _collect(root_node, old_map)

    new_map: dict[str, str] = {}
    for root_node in new_formatted.get("roots", {}).values():
        _collect(root_node, new_map)

    removed_names = [
        name for url, name in old_map.items() if url not in new_map
    ]
    return sorted(removed_names)
