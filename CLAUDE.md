# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install for end users (isolated, version-agnostic)
make install        # requires pipx: brew install pipx && pipx ensurepath

# Install for development (editable, with test deps)
make install-dev

# Uninstall
make uninstall

# Run all tests
make test

# Run a single test file
python3 -m pytest tests/test_chrome.py -v

# Run the CLI
lynq --help
```

## Architecture

**lynq** is a Python CLI daemon that watches Chrome's `Bookmarks` file and commits changes to a private GitHub repository.

### Key data flow

```
Chrome writes Bookmarks file
  → watchdog detects rename/modify event (BookmarkWatcher)
  → debounce timer fires after N seconds (BookmarkEventHandler)
  → build_sync_callback reads all profiles (chrome.py)
  → writes JSON to local git repo (git_ops.py)
  → commits + pushes to GitHub (git_ops.py + github_ops.py)
```

### Module responsibilities

| Module | Role |
|---|---|
| `platforms/` | Discovers Chrome profile paths; dispatches on `sys.platform` |
| `chrome.py` | Reads and sanitises Chrome's Bookmarks JSON |
| `config.py` | Atomic read/write of `~/.lynq/config.json` |
| `git_ops.py` | Local git repo management via gitpython |
| `github_ops.py` | GitHub repo creation and PAT validation via PyGithub |
| `watcher.py` | watchdog file watcher + debounce; `build_sync_callback` wires modules together |
| `daemon.py` | Double-fork daemonise (Unix) / DETACHED_PROCESS (Windows); PID file management |
| `launchagent.py` | macOS LaunchAgent plist generation and `launchctl` lifecycle |
| `cli.py` | Click entry points (`init`, `sync`, `start`, `stop`, `restart`, `status`, `install-service`, `uninstall-service`) |

### Chrome gotcha — atomic writes

Chrome never modifies `Bookmarks` in place. It writes to `Bookmarks.bak` then renames it. The watcher watches the **parent directory** and handles both `FileModifiedEvent` and `FileMovedEvent` (matching on `dest_path`).

### Testing rule

**Never access real Chrome profile paths in tests.** All tests use `tmp_path` with synthetic `Bookmarks` JSON from `tests/fixtures/sample_bookmarks.json`. Platform modules accept an injectable `base_path` parameter for this purpose.

### Runtime paths

| Path | Purpose |
|---|---|
| `~/.lynq/config.json` | User configuration |
| `~/.lynq/repo/` | Local git clone managed by lynq |
| `~/.lynq/lynq.pid` | Daemon PID file |
| `~/.lynq/lynq.log` | Daemon stdout/stderr |
| `~/Library/LaunchAgents/com.lynq.watch.plist` | macOS autostart (optional) |
