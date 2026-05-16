import json
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from watchdog.events import FileModifiedEvent, FileMovedEvent, FileSystemEventHandler
from watchdog.observers import Observer

from lynq import chrome, git_ops, platforms


class BookmarkEventHandler(FileSystemEventHandler):
    def __init__(
        self,
        bookmarks_paths: list[Path],
        callback: Callable[[], None],
        debounce_seconds: float,
    ) -> None:
        super().__init__()
        self._bookmarks_paths = [Path(p) for p in bookmarks_paths]
        self._callback = callback
        self._debounce_seconds = debounce_seconds
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

    def on_modified(self, event: FileModifiedEvent) -> None:
        if not isinstance(event, FileModifiedEvent):
            return
        if Path(event.src_path) in self._bookmarks_paths:
            self._reset_timer()

    def on_moved(self, event: FileMovedEvent) -> None:
        if not isinstance(event, FileMovedEvent):
            return
        if Path(event.dest_path) in self._bookmarks_paths:
            self._reset_timer()

    def _reset_timer(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self._debounce_seconds, self._callback)
            self._timer.daemon = True
            self._timer.start()


class BookmarkWatcher:
    def __init__(
        self,
        bookmarks_paths: list[Path],
        callback: Callable[[], None],
        debounce_seconds: float = 3.0,
    ) -> None:
        self._bookmarks_paths = [Path(p) for p in bookmarks_paths]
        self._callback = callback
        self._debounce_seconds = debounce_seconds
        self._observer: Observer | None = None

    def start(self) -> None:
        if self._observer is not None and self._observer.is_alive():
            raise RuntimeError("BookmarkWatcher is already running")

        handler = BookmarkEventHandler(
            self._bookmarks_paths,
            self._callback,
            self._debounce_seconds,
        )

        observer = Observer()
        watched_dirs = {p.parent for p in self._bookmarks_paths}
        for directory in watched_dirs:
            observer.schedule(handler, str(directory), recursive=False)

        observer.start()
        self._observer = observer

    def stop(self) -> None:
        if self._observer is None:
            return
        self._observer.stop()
        self._observer.join()
        self._observer = None

    def is_running(self) -> bool:
        return self._observer is not None and self._observer.is_alive()


MAX_NAMES_DISPLAY = 10


def _format_name_list(names: list[str]) -> str:
    """Return comma-joined names with optional truncation (no label prefix)."""
    if len(names) <= MAX_NAMES_DISPLAY:
        return ", ".join(names)
    shown = names[:MAX_NAMES_DISPLAY]
    remainder = len(names) - MAX_NAMES_DISPLAY
    return ", ".join(shown) + f", and {remainder} more"


def _read_existing_profile(repo_working_dir: str, profile_name: str) -> dict | None:
    """Read and parse an existing profile JSON from the repo, or return None."""
    profile_path = Path(repo_working_dir) / f"{profile_name}.json"
    if not profile_path.exists():
        return None
    try:
        return json.loads(profile_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def build_sync_callback(config: dict) -> Callable[[], None]:
    def _sync() -> None:
        try:
            all_profiles = platforms.get_chrome_profiles()
            filter_names = config.get("profiles", [])
            if filter_names:
                profiles = [(name, path) for name, path in all_profiles if name in filter_names]
            else:
                profiles = all_profiles

            repo_path = Path(config["local_repo_path"]).expanduser()
            repo = git_ops.init_or_open_repo(repo_path)

            profile_names: list[str] = []
            added_names: list[str] = []
            removed_names: list[str] = []
            for name, path in profiles:
                old_formatted = _read_existing_profile(repo.working_dir, name)
                raw = chrome.read_bookmarks(path)
                formatted = chrome.format_bookmarks(raw)
                added_names.extend(chrome.diff_added(old_formatted, formatted))
                removed_names.extend(chrome.diff_removed(old_formatted, formatted))
                git_ops.write_profile_file(repo_path, name, formatted)
                profile_names.append(name)

            timestamp = datetime.now(timezone.utc).isoformat()
            joined = ", ".join(profile_names)
            message = f"chore: sync bookmarks [{joined}] — {timestamp}"
            body_lines: list[str] = []
            if added_names:
                body_lines.append("Added: " + _format_name_list(sorted(added_names)))
            if removed_names:
                body_lines.append("Removed: " + _format_name_list(sorted(removed_names)))
            if body_lines:
                message += "\n\n" + "\n".join(body_lines)
            git_ops.commit_profiles(repo, profile_names, message)
            git_ops.push_to_remote(repo)
        except Exception as exc:
            print(f"lynq sync error: {exc}", file=sys.stderr)

    return _sync
