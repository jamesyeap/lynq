# AGENTS.md — lynq

> Planning and coordination document for Claude Code agents working in this repository.

---

## Project Overview

**lynq** is a CLI tool that watches Google Chrome's bookmarks file and automatically commits changes to a GitHub repository. Every time Chrome saves its bookmarks, lynq detects the change and pushes a new versioned commit to the user's GitHub repo.

### Key constraints

- **Do not touch real Chrome profiles during testing.** All tests must use temporary directories with synthetic Chrome bookmark fixtures. Never read from or write to an existing Chrome profile.
- Commit all working code using Conventional Commits format.
- Update this file with any non-obvious discoveries about Chrome internals, platform quirks, or architectural decisions.

---

## User Decisions (locked)

| Concern | Decision |
|---|---|
| Platform | macOS + Windows |
| Trigger | File watcher (auto-commit on Chrome save) |
| Storage format | JSON |
| Language | Python |
| GitHub auth | Personal Access Token (PAT) |
| Commit strategy | New commit per detected change |
| Config location | `~/.lynq/config.json` |
| Chrome profiles | All profiles merged into one repo; each profile → separate JSON file |
| Primary remote | GitHub (GitLab support is a stretch goal) |
| GitHub repo visibility | Private by default |
| Process model | Daemon (detach on start, PID file at `~/.lynq/lynq.pid`) |

---

## Architecture

### Directory layout

```
lynq/
├── pyproject.toml            # Package metadata, deps, entry points
├── AGENTS.md                 # This file
├── CLAUDE.md
├── src/
│   └── lynq/
│       ├── __init__.py
│       ├── cli.py            # Click entry points (init, sync, watch, status)
│       ├── config.py         # Read/write ~/.lynq/config.json
│       ├── chrome.py         # Discover Chrome profiles; read Bookmarks file
│       ├── git_ops.py        # Local git operations via gitpython
│       ├── github_ops.py     # GitHub repo creation/push via PyGithub
│       ├── watcher.py        # watchdog file watcher + debounce logic
│       └── platforms/
│           ├── __init__.py
│           ├── macos.py      # macOS Chrome profile paths
│           └── windows.py    # Windows Chrome profile paths
└── tests/
    ├── conftest.py           # Shared fixtures (temp dirs, fake bookmarks)
    ├── test_chrome.py
    ├── test_config.py
    ├── test_git_ops.py
    ├── test_watcher.py
    └── fixtures/
        └── sample_bookmarks.json   # Realistic Chrome Bookmarks JSON for tests
```

### Config schema (`~/.lynq/config.json`)

```json
{
  "github_token": "<PAT>",
  "github_repo": "username/bookmarks",
  "local_repo_path": "~/.lynq/repo",
  "profiles": ["Default", "Profile 1"],
  "debounce_seconds": 3
}
```

### Repo layout (inside the GitHub repository)

```
bookmarks/
├── Default.json
├── Profile 1.json
└── Profile 2.json
```

Each file is the parsed bookmark tree from that Chrome profile, formatted as clean JSON (pretty-printed, 2-space indent).

### Commit message format

```
chore: sync bookmarks [<profile>] — <ISO timestamp>
```

Example: `chore: sync bookmarks [Default] — 2026-05-16T14:23:01`

When multiple profiles change in the same debounce window:

```
chore: sync bookmarks [Default, Profile 1] — 2026-05-16T14:23:01
```

---

## Chrome bookmark file locations

| Platform | Path |
|---|---|
| macOS | `~/Library/Application Support/Google/Chrome/<Profile>/Bookmarks` |
| Windows | `%LOCALAPPDATA%\Google\Chrome\User Data\<Profile>\Bookmarks` |

- Chrome writes the file atomically (writes to `Bookmarks.bak` first, then renames).
- The watcher must watch the **directory**, not just the file, to catch rename events.
- Debounce: Chrome can trigger multiple filesystem events in rapid succession during a single save. Use a 3-second debounce window before committing.

---

## Implementation Phases

### Phase 1 — Project scaffold + bookmark parsing
**Goal:** Installable Python package that can discover and read Chrome bookmarks.

Tasks:
1. Create `pyproject.toml` with dependencies: `click`, `gitpython`, `PyGithub`, `watchdog`
2. Implement `platforms/macos.py` and `platforms/windows.py` — return list of `(profile_name, bookmarks_path)` tuples
3. Implement `chrome.py` — `read_bookmarks(path)` returns the parsed JSON tree
4. Implement `config.py` — `load_config()`, `save_config()`, `default_config()`
5. Unit tests for all of the above (using temp dirs + fixtures, never real Chrome data)

### Phase 2 — Git + GitHub integration
**Goal:** Can commit bookmark JSON to a local git repo and push to GitHub.

Tasks:
1. Implement `git_ops.py` — `init_repo(path)`, `commit_bookmarks(repo, files, message)`, `push(repo)`
2. Implement `github_ops.py` — `ensure_repo_exists(token, repo_name)` creates the remote if absent
3. Integration test: create temp local repo, commit a JSON file, verify git log

### Phase 3 — File watcher
**Goal:** Detects Chrome bookmark changes and triggers a commit.

Tasks:
1. Implement `watcher.py` — `BookmarkWatcher` using watchdog `FileSystemEventHandler`
2. Debounce logic: collect events for `debounce_seconds`, then fire once
3. On trigger: read all changed profiles → write to local repo → commit + push
4. Unit tests using a temp directory with a synthetic Bookmarks file

### Phase 4 — CLI
**Goal:** Full user-facing CLI with daemon process management.

Commands:
- `lynq init` — interactive wizard: asks for PAT, repo name, detects profiles, does initial sync
- `lynq sync` — one-shot manual sync of all profiles
- `lynq start` — daemonise the file watcher (detach, write PID to `~/.lynq/lynq.pid`, log to `~/.lynq/lynq.log`)
- `lynq stop` — read PID file, send SIGTERM, remove PID file
- `lynq restart` — stop + start
- `lynq status` — show config, daemon running/stopped, last commit hash, last sync time

Daemon behaviour:
- Double-fork pattern on macOS/Linux (stdlib `os.fork`); on Windows use `subprocess.Popen` with `DETACHED_PROCESS` flag and a separate `pythonw` invocation.
- Redirect stdout/stderr to `~/.lynq/lynq.log` on detach.
- PID file at `~/.lynq/lynq.pid`; stale PID file is detected and cleaned up on next `start`.

Tasks:
1. Implement all commands in `cli.py` using Click
2. `lynq init` must validate the PAT against GitHub API before saving; create the remote repo as **private**
3. Friendly error messages for: missing config, invalid token, Chrome not found, daemon already running

### Phase 5 — macOS autostart (LaunchAgent)
**Goal:** lynq watch starts automatically on login.

Tasks:
1. `lynq install-service` — writes a `com.lynq.watch.plist` to `~/Library/LaunchAgents/` and loads it
2. `lynq uninstall-service` — unloads and removes the plist
3. Manual verification step (not automated): confirm it survives a logout/login cycle

### Phase 6 — Stretch goals
- GitLab support (swap `github_ops.py` with a `remote_ops.py` abstraction)
- Edge browser support (same JSON format as Chrome, different path)
- Safari support (requires converting `Bookmarks.plist` from binary plist → JSON)

---

## Testing Strategy

### Guiding rule
**Never touch real Chrome profiles.** All tests work against temp directories containing synthetic `Bookmarks` JSON files copied from `tests/fixtures/sample_bookmarks.json`.

### Test levels

| Level | Tool | Scope |
|---|---|---|
| Unit | `pytest` | Each module in isolation (chrome.py, config.py, git_ops.py) |
| Integration | `pytest` + temp dirs | Full sync pipeline: detect change → commit → verify git log |
| Manual / E2E | Real Chrome temp profile | Create a throwaway Chrome profile, run `lynq watch`, add a bookmark, verify GitHub |

### E2E test procedure (manual, using throwaway profile)

1. Create a new Chrome profile named `lynq-test` inside a temp data directory (use `--user-data-dir=<tmp>` Chrome flag — this avoids any existing profiles).
2. Point `~/.lynq/config.json` at that temp profile path.
3. Run `lynq watch` in one terminal.
4. In Chrome, add a bookmark.
5. Verify a new commit appears in the GitHub test repo within ~10 seconds.
6. Delete the temp profile directory and the test GitHub repo when done.

---

## Subagent Delegation Plan

| Task | Subagent model | Notes |
|---|---|---|
| Write implementation code | `claude` (Sonnet) | One subagent per phase; isolated worktree |
| Write/run tests | `claude` (Sonnet) | Separate subagent from code writer |
| Review code before commit | `claude` (Sonnet) | Security + quality review |

Each code-writing subagent should:
1. Work in a git worktree (isolated branch per phase)
2. Commit all working code before returning
3. Update this file with any discoveries

---

## Known Gotchas

- **Chrome atomic writes:** The `Bookmarks` file is replaced via rename from `Bookmarks.bak`, not modified in-place. The watcher must handle `IN_MOVED_TO` / `FileMovedEvent` in addition to `FileModifiedEvent`.
- **Chrome lock file:** Chrome creates `Bookmarks.bak` while writing. Wait until `Bookmarks.bak` disappears (or use the debounce window) before reading.
- **Multiple rapid saves:** Chrome can save bookmarks 2-5 times in quick succession when the user reorganises folders. The debounce window prevents noisy commits.
- **Windows paths:** Use `pathlib.Path` throughout — never string concatenation for paths.
- **gitpython vs subprocess:** Use `gitpython` for programmatic operations; fall back to `subprocess` only if gitpython lacks a needed feature.
