import sys
import time
from pathlib import Path

import click

from lynq import config as cfg
from lynq import daemon
from lynq import git_ops
from lynq import github_ops
from lynq import launchagent
from lynq import platforms
from lynq import watcher as watcher_mod

# ---------------------------------------------------------------------------
# User-facing message constants
# ---------------------------------------------------------------------------

MSG_CONFIG_MISSING = (
    "Config not found. Run `lynq init` to set up lynq."
)
MSG_ALREADY_RUNNING = "lynq is already running (PID {pid})"
MSG_STARTED = "lynq started"
MSG_STOPPED = "lynq stopped"
MSG_NOT_RUNNING = "lynq is not running"
MSG_SYNCED = "Synced {n} profile(s)"
MSG_TOKEN_VALID = "Authenticated as {username}"
MSG_TOKEN_INVALID = "Authentication failed: {error}"
MSG_REPO_READY = "Repository ready: {repo}"
MSG_INIT_SUCCESS = "lynq initialised successfully."
MSG_SERVICE_MACOS_ONLY = "Service installation is only supported on macOS"

TOKEN_MASK_VISIBLE = 4


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_config_or_exit() -> dict:
    try:
        return cfg.load_config()
    except FileNotFoundError:
        click.echo(MSG_CONFIG_MISSING, err=True)
        sys.exit(1)


def _mask_token(token: str) -> str:
    if len(token) <= TOKEN_MASK_VISIBLE:
        return "****"
    return token[:TOKEN_MASK_VISIBLE] + "****"


def _build_runner(config: dict):
    """Return a zero-argument callable that runs the watcher loop."""
    callback = watcher_mod.build_sync_callback(config)

    def _run() -> None:
        all_profiles = platforms.get_chrome_profiles()
        filter_names = config.get("profiles", [])
        if filter_names:
            bookmark_paths = [p for name, p in all_profiles if name in filter_names]
        else:
            bookmark_paths = [p for _, p in all_profiles]

        w = watcher_mod.BookmarkWatcher(
            bookmark_paths,
            callback,
            debounce_seconds=config.get("debounce_seconds", 3),
        )
        w.start()
        try:
            while True:
                time.sleep(1)
        except (KeyboardInterrupt, SystemExit):
            w.stop()

    return _run


def _run_sync(config: dict) -> int:
    """Execute a one-shot sync and return the profile count."""
    callback = watcher_mod.build_sync_callback(config)
    callback()
    filter_names = config.get("profiles", [])
    return len(filter_names) if filter_names else 0


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------


@click.group()
@click.option(
    "--daemon-worker",
    is_flag=True,
    default=False,
    hidden=True,
    help="Internal flag: run watcher loop without forking (Windows only).",
)
@click.pass_context
def main(ctx: click.Context, daemon_worker: bool) -> None:
    ctx.ensure_object(dict)
    ctx.obj["daemon_worker"] = daemon_worker

    if daemon_worker:
        config = _load_config_or_exit()
        runner = _build_runner(config)
        runner()
        ctx.exit(0)


# ---------------------------------------------------------------------------
# lynq init
# ---------------------------------------------------------------------------


@main.command("init")
def cmd_init() -> None:
    """Interactive setup wizard."""
    token = click.prompt("GitHub Personal Access Token", hide_input=True)

    try:
        username = github_ops.validate_token(token)
        click.echo(MSG_TOKEN_VALID.format(username=username))
    except ValueError as exc:
        click.echo(MSG_TOKEN_INVALID.format(error=exc), err=True)
        sys.exit(1)

    default_repo = f"{username}/bookmarks"
    repo_name = click.prompt("GitHub repository (owner/repo)", default=default_repo)

    github_ops.ensure_repo_exists(token, repo_name)
    click.echo(MSG_REPO_READY.format(repo=repo_name))

    profiles = platforms.get_chrome_profiles()
    if profiles:
        click.echo("Detected Chrome profiles:")
        for name, path in profiles:
            click.echo(f"  {name}: {path}")
    else:
        click.echo("No Chrome profiles detected.")

    sync_all = click.confirm("Sync all profiles?", default=True)
    if sync_all:
        selected_profiles = [name for name, _ in profiles]
    else:
        selected_profiles = _prompt_profile_selection(profiles)

    default_repo_path = "~/.lynq/repo"
    local_repo_path = click.prompt("Local repository path", default=default_repo_path)

    config = {
        "github_token": token,
        "github_repo": repo_name,
        "local_repo_path": local_repo_path,
        "profiles": selected_profiles,
        "debounce_seconds": 3,
    }
    cfg.save_config(config)

    clone_url = github_ops.get_clone_url(token, repo_name)
    local_path = Path(local_repo_path).expanduser()
    repo = git_ops.init_or_open_repo(local_path)
    git_ops.set_remote(repo, "origin", clone_url)

    click.echo("Running initial sync...")
    _run_sync(config)

    click.echo(MSG_INIT_SUCCESS)


def _prompt_profile_selection(profiles: list[tuple[str, object]]) -> list[str]:
    selected: list[str] = []
    for name, _ in profiles:
        if click.confirm(f"  Sync profile '{name}'?", default=True):
            selected.append(name)
    return selected


# ---------------------------------------------------------------------------
# lynq sync
# ---------------------------------------------------------------------------


@main.command("sync")
def cmd_sync() -> None:
    """One-shot manual sync."""
    config = _load_config_or_exit()
    n = _run_sync(config)
    click.echo(MSG_SYNCED.format(n=n))


# ---------------------------------------------------------------------------
# lynq start
# ---------------------------------------------------------------------------


@main.command("start")
def cmd_start() -> None:
    """Start the background watcher daemon."""
    config = _load_config_or_exit()

    pid = daemon.read_pid()
    if pid is not None and daemon.is_running(pid):
        click.echo(MSG_ALREADY_RUNNING.format(pid=pid))
        sys.exit(0)

    runner = _build_runner(config)
    daemon.daemonize(runner)
    click.echo(MSG_STARTED)


# ---------------------------------------------------------------------------
# lynq stop
# ---------------------------------------------------------------------------


@main.command("stop")
def cmd_stop() -> None:
    """Stop the background watcher daemon."""
    stopped = daemon.stop_daemon()
    if stopped:
        click.echo(MSG_STOPPED)
    else:
        click.echo(MSG_NOT_RUNNING)


# ---------------------------------------------------------------------------
# lynq restart
# ---------------------------------------------------------------------------


@main.command("restart")
def cmd_restart() -> None:
    """Stop and restart the background watcher daemon."""
    daemon.stop_daemon()

    config = _load_config_or_exit()
    runner = _build_runner(config)
    daemon.daemonize(runner)
    click.echo(MSG_STARTED)


# ---------------------------------------------------------------------------
# lynq status
# ---------------------------------------------------------------------------


@main.command("status")
def cmd_status() -> None:
    """Show configuration and daemon state."""
    config_file = cfg.config_path()
    click.echo(f"Config: {config_file}")

    if not config_file.exists():
        click.echo("Config not found")
        _show_daemon_state()
        return

    try:
        config = cfg.load_config()
    except (FileNotFoundError, ValueError) as exc:
        click.echo(f"Config error: {exc}", err=True)
        _show_daemon_state()
        return

    _show_config_values(config)
    _show_daemon_state()


def _show_config_values(config: dict) -> None:
    token = config.get("github_token", "")
    click.echo(f"  github_token: {_mask_token(token)}")
    click.echo(f"  github_repo:  {config.get('github_repo', '')}")
    click.echo(f"  local_repo_path: {config.get('local_repo_path', '')}")
    click.echo(f"  profiles: {config.get('profiles', [])}")
    click.echo(f"  debounce_seconds: {config.get('debounce_seconds', '')}")


def _show_daemon_state() -> None:
    pid = daemon.read_pid()
    if pid is not None and daemon.is_running(pid):
        click.echo(f"Daemon: running (PID {pid})")
    else:
        click.echo("Daemon: stopped")


# ---------------------------------------------------------------------------
# lynq install-service
# ---------------------------------------------------------------------------


@main.command("install-service")
def cmd_install_service() -> None:
    """Install lynq as a macOS LaunchAgent (runs at login)."""
    if sys.platform != "darwin":
        click.echo(MSG_SERVICE_MACOS_ONLY)
        sys.exit(0)

    try:
        launchagent.install_service()
    except RuntimeError as exc:
        click.echo(str(exc), err=True)
        sys.exit(1)


# ---------------------------------------------------------------------------
# lynq uninstall-service
# ---------------------------------------------------------------------------


@main.command("uninstall-service")
def cmd_uninstall_service() -> None:
    """Uninstall the lynq macOS LaunchAgent."""
    if sys.platform != "darwin":
        click.echo(MSG_SERVICE_MACOS_ONLY)
        sys.exit(0)

    try:
        launchagent.uninstall_service()
    except RuntimeError as exc:
        click.echo(str(exc), err=True)
        sys.exit(1)
